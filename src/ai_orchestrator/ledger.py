"""Append-only JSONL audit ledger and reproducible benchmark summary calculator."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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


def summarize_runs(runs_dir: Path, human_hourly_rate_usd: float = 25.0) -> dict[str, Any]:
    """Compute cost-per-accepted-deliverable metrics across all recorded runs."""
    if not runs_dir.exists():
        return {"total_runs": 0, "approved_runs": 0, "runs": []}

    rows: list[dict[str, Any]] = []
    approved = 0
    total_api_cost = 0.0
    total_human_minutes = 0.0

    for state_file in sorted(runs_dir.glob("*/state.json")):
        data = json.loads(state_file.read_text(encoding="utf-8"))
        api_cost = float(data.get("total_api_cost_usd", 0.0))
        human_min = float(data.get("total_human_minutes", 0.0))
        human_cost = (human_min / 60.0) * human_hourly_rate_usd
        total_cost = api_cost + human_cost
        is_approved = data.get("status") == "approved"
        if is_approved:
            approved += 1
        total_api_cost += api_cost
        total_human_minutes += human_min
        rows.append(
            {
                "run_id": data["run_id"],
                "task_id": data["task_id"],
                "status": data["status"],
                "worker": data["active_worker"],
                "attempts": len(data.get("attempts", [])),
                "api_cost_usd": round(api_cost, 4),
                "human_minutes": round(human_min, 2),
                "effective_total_cost_usd": round(total_cost, 4),
            }
        )

    total_effective = total_api_cost + (total_human_minutes / 60.0) * human_hourly_rate_usd
    return {
        "total_runs": len(rows),
        "approved_runs": approved,
        "acceptance_rate": round(approved / len(rows), 4) if rows else 0.0,
        "total_api_cost_usd": round(total_api_cost, 4),
        "total_human_minutes": round(total_human_minutes, 2),
        "human_hourly_rate_usd": human_hourly_rate_usd,
        "total_effective_cost_usd": round(total_effective, 4),
        "cost_per_approved_deliverable_usd": (
            round(total_effective / approved, 4) if approved > 0 else None
        ),
        "runs": rows,
    }
