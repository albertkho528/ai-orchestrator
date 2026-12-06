"""Append-only JSONL audit ledger and contamination-free benchmark analytics."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_orchestrator.models import RunState
from ai_orchestrator.security import redact_secrets


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def append_event(ledger_path: Path, event_type: str, payload: dict[str, Any]) -> None:
    """Append a secret-redacted audit event to the JSONL ledger."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp_utc": utc_now_iso(),
        "event_type": event_type,
        "payload": payload,
    }
    line = redact_secrets(json.dumps(record, sort_keys=True))
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def summarize_runs(
    runs_dir: Path,
    human_hourly_rate_usd: float = 25.0,
    include_kinds: tuple[str, ...] = ("real", "benchmark"),
) -> dict[str, Any]:
    """Compute cost-per-accepted-deliverable and reliability metrics, excluding demo/test runs by default."""
    if not runs_dir.exists():
        return _empty_summary(human_hourly_rate_usd, include_kinds)

    rows: list[dict[str, Any]] = []
    excluded_demo_or_test = 0
    worker_stats: dict[str, dict[str, Any]] = {}

    approved = 0
    first_pass_approved = 0
    escalated_runs = 0
    total_attempts = 0
    total_transport_failures = 0
    total_impl_failures = 0
    total_api_cost = 0.0
    total_human_minutes = 0.0

    for state_file in sorted(runs_dir.glob("*/state.json")):
        try:
            state = RunState.from_dict(json.loads(state_file.read_text(encoding="utf-8")))
        except (ValueError, KeyError, json.JSONDecodeError):
            continue

        if state.run_kind not in include_kinds:
            excluded_demo_or_test += 1
            continue

        api_cost = float(state.total_api_cost_usd)
        human_min = float(state.total_human_minutes)
        human_cost = (human_min / 60.0) * human_hourly_rate_usd
        total_cost = api_cost + human_cost
        is_approved = state.status == "approved"
        attempts_count = len(state.attempts)
        was_escalated = state.status == "escalated" or any(
            a.worker != state.origin_worker for a in state.attempts
        )
        transport_fails = sum(1 for a in state.attempts if a.transport_failed)
        impl_fails = sum(1 for a in state.attempts if a.verified is False and not a.transport_failed)

        if is_approved:
            approved += 1
            if attempts_count == 1 and state.attempts[0].verified is True:
                first_pass_approved += 1
        if was_escalated:
            escalated_runs += 1

        total_attempts += attempts_count
        total_transport_failures += transport_fails
        total_impl_failures += impl_fails
        total_api_cost += api_cost
        total_human_minutes += human_min

        # Attribute worker stats accurately using approved_author_worker (or origin_worker if not approved)
        wk = state.approved_author_worker or state.origin_worker
        ws = worker_stats.setdefault(
            wk,
            {
                "worker": wk,
                "runs": 0,
                "approved": 0,
                "first_pass": 0,
                "api_cost_usd": 0.0,
                "human_minutes": 0.0,
                "effective_cost_usd": 0.0,
                "transport_failures": 0,
                "impl_failures": 0,
            },
        )
        ws["runs"] += 1
        ws["approved"] += 1 if is_approved else 0
        ws["first_pass"] += 1 if (is_approved and attempts_count == 1) else 0
        ws["api_cost_usd"] += api_cost
        ws["human_minutes"] += human_min
        ws["effective_cost_usd"] += total_cost
        ws["transport_failures"] += transport_fails
        ws["impl_failures"] += impl_fails

        rows.append(
            {
                "run_id": state.run_id,
                "task_id": state.task_id,
                "run_kind": state.run_kind,
                "status": state.status,
                "origin_worker": state.origin_worker,
                "active_worker": state.active_worker,
                "approved_author_worker": state.approved_author_worker,
                "attempts": attempts_count,
                "transport_retries": state.transport_retries_used,
                "implementation_retries": state.implementation_retries_used,
                "api_cost_usd": round(api_cost, 4),
                "human_minutes": round(human_min, 2),
                "effective_total_cost_usd": round(total_cost, 4),
            }
        )

    total_runs = len(rows)
    total_effective = total_api_cost + (total_human_minutes / 60.0) * human_hourly_rate_usd

    by_worker: list[dict[str, Any]] = []
    for ws in worker_stats.values():
        r = ws["runs"]
        app = ws["approved"]
        by_worker.append(
            {
                "worker": ws["worker"],
                "runs": r,
                "approved": app,
                "acceptance_rate": round(app / r, 4) if r else 0.0,
                "first_pass_rate": round(ws["first_pass"] / r, 4) if r else 0.0,
                "api_cost_usd": round(ws["api_cost_usd"], 4),
                "human_minutes": round(ws["human_minutes"], 2),
                "effective_cost_usd": round(ws["effective_cost_usd"], 4),
                "cost_per_approved_usd": round(ws["effective_cost_usd"] / app, 4) if app else None,
                "transport_failures": ws["transport_failures"],
                "impl_failures": ws["impl_failures"],
            }
        )

    return {
        "included_run_kinds": list(include_kinds),
        "excluded_demo_or_test_runs": excluded_demo_or_test,
        "total_runs": total_runs,
        "approved_runs": approved,
        "first_pass_acceptance_rate": round(first_pass_approved / total_runs, 4) if total_runs else 0.0,
        "acceptance_rate": round(approved / total_runs, 4) if total_runs else 0.0,
        "average_attempts_per_run": round(total_attempts / total_runs, 2) if total_runs else 0.0,
        "escalation_rate": round(escalated_runs / total_runs, 4) if total_runs else 0.0,
        "escalations_avoided_rate": round((total_runs - escalated_runs) / total_runs, 4) if total_runs else 0.0,
        "transport_failure_rate": round(total_transport_failures / total_attempts, 4)
        if total_attempts
        else 0.0,
        "implementation_failure_rate": round(total_impl_failures / total_attempts, 4)
        if total_attempts
        else 0.0,
        "total_api_cost_usd": round(total_api_cost, 4),
        "total_human_minutes": round(total_human_minutes, 2),
        "human_hourly_rate_usd": human_hourly_rate_usd,
        "total_effective_cost_usd": round(total_effective, 4),
        "cost_per_approved_deliverable_usd": (
            round(total_effective / approved, 4) if approved > 0 else None
        ),
        "by_worker": sorted(by_worker, key=lambda x: x["runs"], reverse=True),
        "runs": rows,
    }


def _empty_summary(hourly_rate: float, include_kinds: tuple[str, ...]) -> dict[str, Any]:
    return {
        "included_run_kinds": list(include_kinds),
        "excluded_demo_or_test_runs": 0,
        "total_runs": 0,
        "approved_runs": 0,
        "first_pass_acceptance_rate": 0.0,
        "acceptance_rate": 0.0,
        "average_attempts_per_run": 0.0,
        "escalation_rate": 0.0,
        "escalations_avoided_rate": 0.0,
        "transport_failure_rate": 0.0,
        "implementation_failure_rate": 0.0,
        "total_api_cost_usd": 0.0,
        "total_human_minutes": 0.0,
        "human_hourly_rate_usd": hourly_rate,
        "total_effective_cost_usd": 0.0,
        "cost_per_approved_deliverable_usd": None,
        "by_worker": [],
        "runs": [],
    }
