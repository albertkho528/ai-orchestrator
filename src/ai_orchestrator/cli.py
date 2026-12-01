"""Command-line interface for the verification-first AI Orchestrator MVP."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from ai_orchestrator.adapters import OpenAICompatAdapter
from ai_orchestrator.ledger import append_event, summarize_runs, utc_now_iso
from ai_orchestrator.models import AttemptRecord, RunState, TaskSpec
from ai_orchestrator.prompts import build_repair_prompt, build_worker_prompt
from ai_orchestrator.security import check_spend_limit, extract_untrusted_artifact, safe_resolve_under
from ai_orchestrator.verifier import verify_artifact


def _load_spec(path: Path) -> TaskSpec:
    return TaskSpec.from_dict(json.loads(path.read_text(encoding="utf-8")))


def _state_path(runs_dir: Path, run_id: str) -> Path:
    return safe_resolve_under(runs_dir, f"{run_id}/state.json")


def _load_state(runs_dir: Path, run_id: str) -> RunState:
    path = _state_path(runs_dir, run_id)
    if not path.exists():
        raise FileNotFoundError(f"Run `{run_id}` not found at {path}")
    return RunState.from_dict(json.loads(path.read_text(encoding="utf-8")))


def _save_state(runs_dir: Path, state: RunState) -> None:
    path = _state_path(runs_dir, state.run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    state.updated_at_utc = utc_now_iso()
    path.write_text(json.dumps(state.to_dict(), indent=2) + "\n", encoding="utf-8")


def cmd_prepare(args: argparse.Namespace) -> int:
    spec_path = Path(args.task).resolve()
    spec = _load_spec(spec_path)
    runs_dir = Path(args.runs_dir).resolve()
    run_id = args.run_id or f"{spec.task_id}-run"
    run_dir = safe_resolve_under(runs_dir, run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    worker = args.worker or spec.default_worker
    prompt_text = build_worker_prompt(spec, worker)
    prompt_file = run_dir / "attempt_01_prompt.md"
    prompt_file.write_text(prompt_text, encoding="utf-8")

    now = utc_now_iso()
    attempt = AttemptRecord(
        attempt_number=1,
        worker=worker,
        prompt_file=prompt_file.name,
        created_at_utc=now,
    )
    state = RunState(
        run_id=run_id,
        task_id=spec.task_id,
        task_spec_path=str(spec_path),
        status="awaiting_response",
        active_worker=worker,
        attempts=[attempt],
        created_at_utc=now,
        updated_at_utc=now,
    )
    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "run_prepared",
        {"run_id": run_id, "task_id": spec.task_id, "worker": worker},
    )

    print(f"Prepared run `{run_id}` for worker `{worker}`.")
    print(f"Prompt file: {prompt_file}")
    print(
        "Next step: Copy the prompt into your free AI web chat (e.g. chat.deepseek.com), "
        "save the reply to a text file, and run `ai-orchestrator import`."
    )
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).resolve()
    state = _load_state(runs_dir, args.run_id)
    spec = _load_spec(Path(state.task_spec_path))
    run_dir = safe_resolve_under(runs_dir, state.run_id)
    attempt = state.attempts[-1]

    if args.response_file == "-":
        raw_text = sys.stdin.read()
    else:
        raw_text = Path(args.response_file).read_text(encoding="utf-8")

    raw_file = run_dir / f"attempt_{attempt.attempt_number:02d}_raw_response.txt"
    raw_file.write_text(raw_text, encoding="utf-8")
    attempt.raw_response_file = raw_file.name
    attempt.human_minutes += float(args.human_minutes)
    attempt.api_cost_usd += float(args.api_cost_usd)
    state.total_human_minutes += float(args.human_minutes)
    state.total_api_cost_usd += float(args.api_cost_usd)

    extracted = extract_untrusted_artifact(raw_text, spec.output_format)
    artifact_name = f"attempt_{attempt.attempt_number:02d}_{spec.output_filename}"
    artifact_path = safe_resolve_under(run_dir, artifact_name)
    artifact_path.write_text(extracted + "\n", encoding="utf-8")
    attempt.extracted_artifact_file = artifact_path.name

    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "response_imported",
        {
            "run_id": state.run_id,
            "attempt": attempt.attempt_number,
            "artifact": artifact_path.name,
            "human_minutes": args.human_minutes,
        },
    )
    print(f"Imported attempt #{attempt.attempt_number} -> {artifact_path}")
    print(f"Next step: Run `ai-orchestrator verify --run-id {state.run_id}`.")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).resolve()
    state = _load_state(runs_dir, args.run_id)
    spec_path = Path(state.task_spec_path)
    spec = _load_spec(spec_path)
    run_dir = safe_resolve_under(runs_dir, state.run_id)
    attempt = state.attempts[-1]

    if not attempt.extracted_artifact_file:
        print("No imported artifact found for the latest attempt.", file=sys.stderr)
        return 2

    artifact_path = safe_resolve_under(run_dir, attempt.extracted_artifact_file)
    checks = verify_artifact(spec, artifact_path, spec_path.parent)
    attempt.checks = checks
    all_passed = all(c.passed for c in checks)
    attempt.verified = all_passed
    state.status = "verified" if all_passed else "failed_verification"

    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "attempt_verified",
        {
            "run_id": state.run_id,
            "attempt": attempt.attempt_number,
            "passed": all_passed,
            "checks": [c.to_dict() for c in checks],
        },
    )

    for c in checks:
        mark = "PASS" if c.passed else "FAIL"
        print(f"[{mark}] {c.name} ({c.kind}): {c.message}")

    if all_passed:
        print(
            f"\nAll checks passed! Review `{artifact_path}` and run "
            f"`ai-orchestrator approve --run-id {state.run_id}`."
        )
        return 0

    print(
        f"\nVerification failed. Run `ai-orchestrator repair --run-id {state.run_id}` "
        "to generate a targeted repair prompt or escalate."
    )
    return 1


def cmd_repair(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).resolve()
    state = _load_state(runs_dir, args.run_id)
    spec = _load_spec(Path(state.task_spec_path))
    run_dir = safe_resolve_under(runs_dir, state.run_id)
    prev = state.attempts[-1]

    if prev.verified is True:
        print("Latest attempt already passed verification. No repair needed.")
        return 0

    retries_used = len(state.attempts) - 1
    escalating = retries_used >= spec.budget.max_retries
    next_worker = args.worker or (spec.escalation_worker if escalating else state.active_worker)
    next_num = prev.attempt_number + 1

    prev_artifact_text = ""
    if prev.extracted_artifact_file:
        prev_artifact_text = safe_resolve_under(run_dir, prev.extracted_artifact_file).read_text(
            encoding="utf-8"
        )

    prompt_text = build_repair_prompt(spec, next_worker, prev.attempt_number, prev.checks, prev_artifact_text)
    prompt_file = run_dir / f"attempt_{next_num:02d}_repair_prompt.md"
    prompt_file.write_text(prompt_text, encoding="utf-8")

    state.active_worker = next_worker
    state.status = "escalated" if escalating else "awaiting_response"
    state.attempts.append(
        AttemptRecord(
            attempt_number=next_num,
            worker=next_worker,
            prompt_file=prompt_file.name,
            created_at_utc=utc_now_iso(),
            notes="Escalated after max_retries reached." if escalating else "Repair attempt.",
        )
    )
    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "repair_prepared",
        {
            "run_id": state.run_id,
            "attempt": next_num,
            "worker": next_worker,
            "escalated": escalating,
        },
    )

    if escalating:
        print(
            f"Retry cap ({spec.budget.max_retries}) reached. Escalated to `{next_worker}`."
        )
    else:
        print(f"Prepared repair attempt #{next_num} for `{next_worker}`.")
    print(f"Repair prompt: {prompt_file}")
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).resolve()
    state = _load_state(runs_dir, args.run_id)
    spec = _load_spec(Path(state.task_spec_path))
    run_dir = safe_resolve_under(runs_dir, state.run_id)
    attempt = state.attempts[-1]

    if attempt.verified is not True:
        print("Cannot approve: latest attempt has not passed verification.", file=sys.stderr)
        return 2

    src = safe_resolve_under(run_dir, str(attempt.extracted_artifact_file))
    approved_dir = safe_resolve_under(runs_dir, "approved")
    approved_dir.mkdir(parents=True, exist_ok=True)
    dest = safe_resolve_under(approved_dir, f"{state.run_id}_{spec.output_filename}")
    shutil.copy2(src, dest)

    state.status = "approved"
    state.approved_artifact = str(dest)
    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "deliverable_approved",
        {"run_id": state.run_id, "approved_artifact": str(dest)},
    )
    print(f"Approved deliverable saved to: {dest}")
    return 0


def cmd_run_api(args: argparse.Namespace) -> int:
    """Optional API execution path using the exact same task spec and verifier."""
    runs_dir = Path(args.runs_dir).resolve()
    state = _load_state(runs_dir, args.run_id)
    spec = _load_spec(Path(state.task_spec_path))
    run_dir = safe_resolve_under(runs_dir, state.run_id)
    attempt = state.attempts[-1]

    check_spend_limit(
        current_spend_usd=state.total_api_cost_usd,
        estimated_call_usd=float(args.estimated_cost_usd),
        max_cost_usd=spec.budget.max_cost_usd,
        require_approval_above_usd=spec.budget.require_approval_above_usd,
        approved=bool(args.approve_spend),
    )

    prompt_text = safe_resolve_under(run_dir, attempt.prompt_file).read_text(encoding="utf-8")
    adapter = OpenAICompatAdapter(
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        input_price_per_m=float(args.input_price_per_m),
        output_price_per_m=float(args.output_price_per_m),
    )
    response = adapter.execute(prompt_text)

    raw_file = run_dir / f"attempt_{attempt.attempt_number:02d}_raw_response.txt"
    raw_file.write_text(response.raw_text, encoding="utf-8")
    attempt.raw_response_file = raw_file.name
    attempt.worker = response.worker
    attempt.api_cost_usd += response.api_cost_usd
    state.total_api_cost_usd += response.api_cost_usd

    extracted = extract_untrusted_artifact(response.raw_text, spec.output_format)
    artifact_path = safe_resolve_under(
        run_dir, f"attempt_{attempt.attempt_number:02d}_{spec.output_filename}"
    )
    artifact_path.write_text(extracted + "\n", encoding="utf-8")
    attempt.extracted_artifact_file = artifact_path.name

    _save_state(runs_dir, state)
    append_event(
        runs_dir / "audit_ledger.jsonl",
        "api_response_received",
        {
            "run_id": state.run_id,
            "worker": response.worker,
            "api_cost_usd": response.api_cost_usd,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
        },
    )
    print(f"API response saved to {artifact_path} (cost: ${response.api_cost_usd:.5f}).")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    summary = summarize_runs(Path(args.runs_dir).resolve(), float(args.hourly_rate))
    print(json.dumps(summary, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-orchestrator",
        description="Verification-first thin harness for free GUI, local, and API AI workflows.",
    )
    parser.add_argument(
        "--runs-dir",
        default=".orchestrator_runs",
        help="Directory where run state, prompts, and audit logs are stored.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare", help="Create a run and compile the initial worker prompt.")
    p_prep.add_argument("--task", required=True, help="Path to task.json specification.")
    p_prep.add_argument("--run-id", help="Optional custom run identifier.")
    p_prep.add_argument("--worker", help="Override default worker label.")
    p_prep.set_defaults(func=cmd_prepare)

    p_imp = sub.add_parser("import", help="Import a manual AI web-GUI response into a run.")
    p_imp.add_argument("--run-id", required=True)
    p_imp.add_argument("--response-file", required=True, help="Path to saved reply or '-' for stdin.")
    p_imp.add_argument("--human-minutes", type=float, default=2.0, help="Your manual time spent (minutes).")
    p_imp.add_argument("--api-cost-usd", type=float, default=0.0, help="Optional API cost override.")
    p_imp.set_defaults(func=cmd_import)

    p_ver = sub.add_parser("verify", help="Run deterministic checks on the latest imported artifact.")
    p_ver.add_argument("--run-id", required=True)
    p_ver.set_defaults(func=cmd_verify)

    p_rep = sub.add_parser("repair", help="Generate a targeted repair prompt or escalate after retry cap.")
    p_rep.add_argument("--run-id", required=True)
    p_rep.add_argument("--worker", help="Optional override worker label.")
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
    p_rpt.add_argument("--hourly-rate", type=float, default=25.0, help="Assumed human time value (USD/hr).")
    p_rpt.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
