"""Command-line interface for ai-orchestrator v0.2.0 (preserves all v0.1.0 commands + adds dashboard/diagnostics)."""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from ai_orchestrator.engine import DuplicateArtifactError, OrchestratorEngine, OrchestratorError
from ai_orchestrator.models import VALID_RUN_KINDS


def _engine(args: argparse.Namespace) -> OrchestratorEngine:
    return OrchestratorEngine(runs_dir=Path(args.runs_dir))


def _out(data: dict, as_json: bool, lines: list[str]) -> None:
    if as_json:
        print(json.dumps(data, indent=2))
    else:
        for ln in lines:
            print(ln)


def cmd_prepare(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.prepare_run(
        task_path=Path(args.task),
        run_id=args.run_id,
        worker=args.worker,
        run_kind=args.run_kind,
    )
    st = res["state"]
    _out(
        res,
        args.json,
        [
            f"Prepared run `{st['run_id']}` (kind={st['run_kind']}) for worker `{st['active_worker']}`.",
            f"Prompt file: {res['prompt_file']}",
            f"Next action: {res['next_action']}",
        ],
    )
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    eng = _engine(args)
    raw_text = (
        sys.stdin.read()
        if args.response_file == "-"
        else Path(args.response_file).read_text(encoding="utf-8")
    )
    res = eng.import_response(
        run_id=args.run_id,
        raw_text=raw_text,
        import_mode=args.import_mode,
        human_minutes=float(args.human_minutes),
        api_cost_usd=float(args.api_cost_usd),
        block_index=args.block_index,
        author_worker=args.author_worker,
    )
    ext = res["extraction"]
    lines = [
        f"Imported attempt #{res['state']['attempts'][-1]['attempt_number']} ({ext['mode_used']}) -> {res['artifact_path']}",
        f"SHA-256: {ext['artifact_sha256'][:16]}",
    ]
    for w in ext["warnings"]:
        lines.append(f"[WARN] {w}")
    lines.append(f"Next action: {res['next_action']}")
    _out(res, args.json, lines)
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.verify_run(run_id=args.run_id, sandbox_mode=args.sandbox)
    lines = []
    for c in res["checks"]:
        mark = c["status"].upper()
        loc = f" [{c['file_line']}]" if c.get("file_line") else ""
        lines.append(f"[{mark}] {c['name']} ({c['kind']}){loc}: {c['message']}")
        if c["status"] == "failed" and c.get("recommended_action"):
            lines.append(f"       Action: {c['recommended_action']}")
    lines.append(f"\nNext action: {res['next_action']}")
    _out(res, args.json, lines)
    return 0 if res["passed"] else 1


def cmd_repair(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.repair_run(
        run_id=args.run_id,
        worker=args.worker,
        transport_only=bool(args.transport_only),
    )
    st = res["state"]
    latest = st["attempts"][-1]
    msg = (
        f"Retry cap reached. Escalated attempt #{latest['attempt_number']} to `{latest['worker']}`."
        if res["escalated"]
        else f"Prepared attempt #{latest['attempt_number']} for `{latest['worker']}`."
    )
    _out(
        res,
        args.json,
        [msg, f"Prompt file: {res['prompt_file']}", f"Next action: {res['next_action']}"],
    )
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.approve_run(run_id=args.run_id)
    _out(
        res,
        args.json,
        [
            f"Approved deliverable saved to: {res['approved_artifact']}",
            f"Provenance manifest: {res['provenance_file']}",
        ],
    )
    return 0


def cmd_run_api(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.run_api_attempt(
        run_id=args.run_id,
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        estimated_cost_usd=float(args.estimated_cost_usd),
        input_price_per_m=float(args.input_price_per_m),
        output_price_per_m=float(args.output_price_per_m),
        approve_spend=bool(args.approve_spend),
    )
    _out(
        res,
        args.json,
        [
            f"API response imported -> {res['artifact_path']}",
            f"Next action: {res['next_action']}",
        ],
    )
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    eng = _engine(args)
    kinds = tuple(VALID_RUN_KINDS) if args.include_demo else ("real", "benchmark")
    summary = eng.get_report(hourly_rate=float(args.hourly_rate), include_kinds=kinds)
    print(json.dumps(summary, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    eng = _engine(args)
    if args.run_id:
        detail = eng.get_run_detail(args.run_id)
        st = detail["state"]
        _out(
            detail,
            args.json,
            [
                f"Run: {st['run_id']} | Task: {st['task_id']} | Kind: {st['run_kind']}",
                f"Status: {st['status']} | Active worker: {st['active_worker']} | Attempts: {len(st['attempts'])}",
                f"Retries (impl/transport): {st['implementation_retries_used']} / {st['transport_retries_used']}",
                f"Spend: ${st['total_api_cost_usd']:.4f} API, {st['total_human_minutes']:.1f} human min",
                f"Next action: {detail['next_action']}",
            ],
        )
        return 0
    runs = eng.list_runs()
    if args.json:
        print(json.dumps(runs, indent=2))
        return 0
    if not runs:
        print("No runs found.")
        return 0
    for r in runs:
        print(
            f"{r['run_id']:<28} {r['status']:<20} {r['run_kind']:<10} "
            f"attempts={len(r['attempts'])} worker={r['active_worker']}"
        )
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    eng = _engine(args)
    detail = eng.get_run_detail(args.run_id)
    print(json.dumps(detail["state"], indent=2))
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    eng = _engine(args)
    print(eng.diff_attempts(args.run_id, int(args.attempt_a), int(args.attempt_b)))
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.cancel_run(args.run_id, reason=args.reason)
    _out(res, args.json, [f"Cancelled run `{args.run_id}`: {args.reason}"])
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.export_approved(args.run_id, Path(args.dest_dir))
    _out(res, args.json, [f"Exported approved artifact to {res['artifact']}"])
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    eng = _engine(args)
    info = eng.run_doctor()
    lines = [
        f"ai-orchestrator v{info['orchestrator_version']} | Python {info['python_version']} ({info['platform']})",
        f"Runs dir: {info['runs_dir']} ({info['storage_kb']} KB, {info['active_runs_count']} runs)",
        f"Git available: {info['git_available']}",
        f"Sandbox mode: {info['sandbox']['mode']}",
    ]
    if info["sandbox"].get("warning"):
        lines.append(f"[SECURITY NOTE] {info['sandbox']['warning']}")
    _out(info, args.json, lines)
    return 0



def cmd_recommend(args: argparse.Namespace) -> int:
    eng = _engine(args)
    kinds = tuple(VALID_RUN_KINDS) if args.include_demo else ("real", "benchmark")
    rec = eng.get_recommendations(
        domain=args.domain,
        max_cost_usd=float(args.max_cost),
        hourly_rate=float(args.hourly_rate),
        include_kinds=kinds,
        prefer_automated=bool(args.prefer_automated),
        top_k=int(args.top),
    )
    lines = [
        f"Model recommendations for domain `{rec['domain']}` (bucket={rec['domain_bucket']}, priors as of {rec['as_of']}):",
        f"Recommended primary: {rec['recommended_primary']} | Escalation: {rec['recommended_escalation']}",
    ]
    for idx, m in enumerate(rec["models"], start=1):
        lines.append(
            f"  {idx}. {m['label']} ({m['id']}) — score {m['score']}/100 [{m['source_badge']}]"
        )
        lines.append(f"     {m['reason']}")
    _out(rec, args.json, lines)
    return 0


def cmd_auto_run(args: argparse.Namespace) -> int:
    eng = _engine(args)
    res = eng.auto_run(
        run_id=args.run_id,
        sandbox_mode=args.sandbox,
        approve_spend=bool(args.approve_spend),
        auto_approve=bool(args.auto_approve),
        max_steps=int(args.max_steps),
    )
    st = res["state"]
    lines = [
        f"Auto-run completed for `{st['run_id']}` -> status={st['status']} ({len(res['steps'])} steps).",
        f"Active worker: {st['active_worker']} | Attempts: {len(st['attempts'])}",
        f"Next action: {res['next_action']}",
    ]
    _out(res, args.json, lines)
    return 0 if st["status"] in {"verified", "approved"} else 1



def cmd_bench(args: argparse.Namespace) -> int:
    eng = _engine(args)
    workers = [w.strip() for w in args.workers.split(",") if w.strip()]
    res = eng.run_benchmark_suite(
        workers=workers,
        sandbox_mode=args.sandbox,
        approve_spend=bool(args.approve_spend),
    )
    lines = [
        f"ai-orchestrator Benchmark Suite ({res['suite_version']}) across {len(workers)} model(s) x {res['tasks_count']} tasks:",
        f"Best Quadrant Champion: {res['quadrant_summary']['recommended_primary']} ({res['quadrant_summary']['recommended_primary_quadrant']})",
    ]
    for r in res["runs"]:
        lines.append(f"  - {r['run_id']} | {r['worker']} | {r['task_id']} -> {r['status']} ({r['mode']})")
    _out(res, args.json, lines)
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    from ai_orchestrator.dashboard import serve_dashboard

    serve_dashboard(
        runs_dir=Path(args.runs_dir),
        host=args.host,
        port=int(args.port),
        open_browser=not args.no_browser,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-orchestrator",
        description="Verification-first harness for free AI web GUIs, local models, and APIs.",
    )
    parser.add_argument(
        "--runs-dir",
        default=".orchestrator_runs",
        help="Directory where run state, prompts, and audit logs are stored.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument("--verbose", action="store_true", help="Show full tracebacks on error.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare", help="Create a run and compile the initial worker prompt.")
    p_prep.add_argument("--task", required=True, help="Path to task.json specification.")
    p_prep.add_argument("--run-id", help="Optional custom run identifier.")
    p_prep.add_argument("--worker", help="Override default worker label.")
    p_prep.add_argument(
        "--run-kind",
        default="real",
        choices=sorted(VALID_RUN_KINDS),
        help="Classify run to prevent demo/test fixtures from contaminating real benchmarks.",
    )
    p_prep.set_defaults(func=cmd_prepare)

    p_imp = sub.add_parser("import", help="Import a manual AI web-GUI response or source file.")
    p_imp.add_argument("--run-id", required=True)
    p_imp.add_argument("--response-file", required=True, help="Path to saved reply/file or '-' for stdin.")
    p_imp.add_argument(
        "--import-mode",
        default="auto",
        choices=["auto", "raw", "fenced", "delimiter"],
        help="Use 'raw' for direct file downloads or Copy-Code pastes.",
    )
    p_imp.add_argument("--block-index", type=int, default=None, help="Select specific fenced code block index.")
    p_imp.add_argument("--human-minutes", type=float, default=2.0, help="Your manual time spent (minutes).")
    p_imp.add_argument("--api-cost-usd", type=float, default=0.0, help="Optional API cost override.")
    p_imp.add_argument("--author-worker", default=None, help="Override attributed author worker for provenance.")
    p_imp.set_defaults(func=cmd_import)

    p_ver = sub.add_parser("verify", help="Run deterministic checks on the latest imported artifact.")
    p_ver.add_argument("--run-id", required=True)
    p_ver.add_argument(
        "--sandbox",
        default="subprocess",
        choices=["subprocess", "docker", "auto"],
        help="Execution isolation mode for python_script verifiers.",
    )
    p_ver.set_defaults(func=cmd_verify)

    p_rep = sub.add_parser("repair", help="Generate a targeted repair prompt or escalate after retry cap.")
    p_rep.add_argument("--run-id", required=True)
    p_rep.add_argument("--worker", help="Optional override worker label.")
    p_rep.add_argument(
        "--transport-only",
        action="store_true",
        help="Retry formatting/transport without consuming an implementation retry.",
    )
    p_rep.set_defaults(func=cmd_repair)

    p_app = sub.add_parser("approve", help="Promote a verified artifact to the approved deliverables folder.")
    p_app.add_argument("--run-id", required=True)
    p_app.set_defaults(func=cmd_approve)

    p_api = sub.add_parser("run-api", help="Execute the current prompt via an OpenAI-compatible API.")
    p_api.add_argument("--run-id", required=True)
    p_api.add_argument("--model", required=True)
    p_api.add_argument("--base-url", required=True)
    p_api.add_argument("--api-key-env", default="AI_ORCHESTRATOR_API_KEY")
    p_api.add_argument("--estimated-cost-usd", type=float, default=0.0)
    p_api.add_argument("--input-price-per-m", type=float, default=0.0)
    p_api.add_argument("--output-price-per-m", type=float, default=0.0)
    p_api.add_argument("--approve-spend", action="store_true")
    p_api.set_defaults(func=cmd_run_api)

    p_rpt = sub.add_parser("report", help="Print cost-per-accepted-deliverable benchmark metrics.")
    p_rpt.add_argument("--hourly-rate", type=float, default=25.0)
    p_rpt.add_argument(
        "--include-demo",
        action="store_true",
        help="Include demo and test runs (excluded by default to prevent contamination).",
    )
    p_rpt.set_defaults(func=cmd_report)

    p_st = sub.add_parser("status", help="Show status of all runs or a single run.")
    p_st.add_argument("--run-id", default=None)
    p_st.set_defaults(func=cmd_status)

    p_ins = sub.add_parser("inspect", help="Print full JSON state of a run.")
    p_ins.add_argument("--run-id", required=True)
    p_ins.set_defaults(func=cmd_inspect)

    p_diff = sub.add_parser("diff", help="Show unified diff between two attempts.")
    p_diff.add_argument("--run-id", required=True)
    p_diff.add_argument("attempt_a", type=int)
    p_diff.add_argument("attempt_b", type=int)
    p_diff.set_defaults(func=cmd_diff)

    p_can = sub.add_parser("cancel", help="Cancel an in-progress run.")
    p_can.add_argument("--run-id", required=True)
    p_can.add_argument("--reason", default="Cancelled by user")
    p_can.set_defaults(func=cmd_cancel)

    p_exp = sub.add_parser("export", help="Export an approved deliverable and provenance manifest.")
    p_exp.add_argument("--run-id", required=True)
    p_exp.add_argument("--dest-dir", required=True)
    p_exp.set_defaults(func=cmd_export)

    p_doc = sub.add_parser("doctor", help="Check Python environment, storage, and sandbox availability.")
    p_doc.set_defaults(func=cmd_doctor)

    p_dash = sub.add_parser("dashboard", help="Launch the local localhost web dashboard.")
    p_dash.add_argument("--host", default="127.0.0.1", help="Bind host (defaults to localhost 127.0.0.1).")
    p_dash.add_argument("--port", type=int, default=8765, help="Local TCP port.")
    p_dash.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser.")
    p_dash.set_defaults(func=cmd_dashboard)

    p_rec = sub.add_parser("recommend", help="Recommend models using dated public priors + verified local ledger.")
    p_rec.add_argument("--domain", default="general", help="Task domain (coding, quant_finance, json, sql, general).")
    p_rec.add_argument("--max-cost", type=float, default=0.0, help="Maximum API budget in USD (0 prioritizes free/local).")
    p_rec.add_argument("--hourly-rate", type=float, default=25.0)
    p_rec.add_argument("--include-demo", action="store_true")
    p_rec.add_argument("--prefer-automated", action="store_true")
    p_rec.add_argument("--top", type=int, default=5)
    p_rec.set_defaults(func=cmd_recommend)

    p_auto = sub.add_parser("auto-run", help="Run automated API/Ollama execute -> verify -> repair/escalate loop.")
    p_auto.add_argument("--run-id", required=True)
    p_auto.add_argument("--sandbox", default="subprocess", choices=["subprocess", "docker", "auto"])
    p_auto.add_argument("--approve-spend", action="store_true")
    p_auto.add_argument("--auto-approve", action="store_true")
    p_auto.add_argument("--max-steps", type=int, default=6)
    p_auto.set_defaults(func=cmd_auto_run)

    p_bench = sub.add_parser("bench", help="Run our built-in ai-orchestrator Benchmark Suite across models.")
    p_bench.add_argument("--workers", required=True, help="Comma-separated worker IDs to benchmark.")
    p_bench.add_argument("--sandbox", default="subprocess", choices=["subprocess", "docker", "auto"])
    p_bench.add_argument("--approve-spend", action="store_true")
    p_bench.set_defaults(func=cmd_bench)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except DuplicateArtifactError as exc:
        print(f"Duplicate artifact: {exc}", file=sys.stderr)
        return 3
    except (OrchestratorError, PermissionError, ValueError, FileNotFoundError) as exc:
        if args.verbose:
            traceback.print_exc()
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
