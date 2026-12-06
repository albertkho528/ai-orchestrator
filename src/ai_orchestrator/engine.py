"""Unified orchestration engine shared by both the CLI and local web dashboard."""

from __future__ import annotations

import difflib
import json
import os
import platform
import shutil
import sys
import time
from contextlib import contextmanager
import queue
import threading
from pathlib import Path
from typing import Any, Callable, Iterator

from ai_orchestrator import __version__
from ai_orchestrator.adapters import OpenAICompatAdapter
from ai_orchestrator.ledger import append_event, summarize_runs, utc_now_iso
from ai_orchestrator.models import AttemptRecord, DEFAULT_PROVIDERS, RunState, TaskSpec
from ai_orchestrator.prompts import build_repair_prompt, build_worker_prompt
from ai_orchestrator.security import (
    check_spend_limit,
    detect_docker_sandbox,
    safe_resolve_under,
)
from ai_orchestrator.transport import ExtractionReport, compute_sha256, extract_artifact
from ai_orchestrator.recommender import load_priors, recommend_models, save_priors
from ai_orchestrator.verifier import verify_artifact


class EventBus:
    """Thread-safe in-process pub/sub bus powering live SSE dashboard updates."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=64)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = {"event": event_type, "payload": payload, "timestamp_utc": utc_now_iso()}
        with self._lock:
            dead: list[queue.Queue[dict[str, Any]]] = []
            for q in self._subscribers:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._subscribers.remove(q)


class OrchestratorError(RuntimeError):
    """Base user-facing operational error."""


class StateTransitionError(OrchestratorError):
    """Raised when an invalid workflow state transition is attempted."""


class DuplicateArtifactError(OrchestratorError):
    """Raised when an identical artifact hash is re-submitted in the same run."""


class OrchestratorEngine:
    """Single source of truth for task management, run state machine, verification, and analytics."""

    def __init__(self, runs_dir: Path, workspace_root: Path | None = None) -> None:
        self.runs_dir = runs_dir.resolve()
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.ledger_path = self.runs_dir / "audit_ledger.jsonl"
        self.providers_path = self.runs_dir / "providers.json"
        self.event_bus = EventBus()

    @contextmanager
    def _run_lock(self, run_id: str, timeout_sec: float = 5.0) -> Iterator[None]:
        """Advisory lockfile preventing simultaneous CLI + Dashboard corruption."""
        lock_dir = self.runs_dir / ".locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        lock_path = safe_resolve_under(lock_dir, f"{run_id}.lock")
        deadline = time.monotonic() + timeout_sec
        acquired = False
        while time.monotonic() < deadline:
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()}".encode("ascii"))
                os.close(fd)
                acquired = True
                break
            except FileExistsError:
                time.sleep(0.05)
        if not acquired:
            raise OrchestratorError(f"Timed out waiting for lock on run `{run_id}`.")
        try:
            yield
        finally:
            try:
                lock_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _state_path(self, run_id: str) -> Path:
        return safe_resolve_under(self.runs_dir, f"{run_id}/state.json")

    def load_spec(self, path: Path) -> TaskSpec:
        if not path.exists():
            raise OrchestratorError(f"Task specification not found: {path}")
        return TaskSpec.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def load_state(self, run_id: str) -> RunState:
        path = self._state_path(run_id)
        if not path.exists():
            raise OrchestratorError(f"Run `{run_id}` not found.")
        return RunState.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def _save_state_atomic(self, state: RunState) -> None:
        path = self._state_path(state.run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        state.updated_at_utc = utc_now_iso()
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(state.to_dict(), indent=2) + "\n", encoding="utf-8")
        os.replace(tmp_path, path)
        self.event_bus.publish(
            "run_updated",
            {
                "run_id": state.run_id,
                "status": state.status,
                "active_worker": state.active_worker,
                "attempts": len(state.attempts),
                "updated_at_utc": state.updated_at_utc,
            },
        )

    # ------------------------------------------------------------------
    # State-machine operations
    # ------------------------------------------------------------------
    def prepare_run(
        self,
        task_path: Path,
        run_id: str | None = None,
        worker: str | None = None,
        run_kind: str = "real",
    ) -> dict[str, Any]:
        spec_path = task_path.resolve()
        spec = self.load_spec(spec_path)
        rid = run_id or f"{spec.task_id}-{int(time.time())}"
        run_dir = safe_resolve_under(self.runs_dir, rid)
        if (run_dir / "state.json").exists():
            raise StateTransitionError(
                f"Run `{rid}` already exists. Choose a new --run-id to prevent accidental overwrite."
            )
        run_dir.mkdir(parents=True, exist_ok=True)

        chosen_worker = worker or spec.default_worker
        prompt_text = build_worker_prompt(spec, chosen_worker)
        prompt_file = run_dir / "attempt_01_prompt.md"
        prompt_file.write_text(prompt_text, encoding="utf-8")

        now = utc_now_iso()
        attempt = AttemptRecord(
            attempt_number=1,
            worker=chosen_worker,
            author_worker=chosen_worker,
            prompt_file=prompt_file.name,
            created_at_utc=now,
        )
        state = RunState(
            run_id=rid,
            task_id=spec.task_id,
            task_spec_path=str(spec_path),
            status="awaiting_response",
            run_kind=run_kind,
            origin_worker=chosen_worker,
            active_worker=chosen_worker,
            attempts=[attempt],
            created_at_utc=now,
            updated_at_utc=now,
        )
        with self._run_lock(rid):
            self._save_state_atomic(state)
        append_event(
            self.ledger_path,
            "run_prepared",
            {"run_id": rid, "task_id": spec.task_id, "worker": chosen_worker, "run_kind": run_kind},
        )
        return {
            "state": state.to_dict(),
            "prompt_file": str(prompt_file),
            "prompt_text": prompt_text,
            "next_action": self.describe_next_action(state),
        }

    def preview_extraction(
        self,
        run_id: str,
        raw_text: str,
        import_mode: str = "auto",
        block_index: int | None = None,
    ) -> dict[str, Any]:
        state = self.load_state(run_id)
        spec = self.load_spec(Path(state.task_spec_path))
        report = extract_artifact(raw_text, spec.output_format, mode=import_mode, block_index=block_index)
        prior_hashes = {a.artifact_sha256 for a in state.attempts if a.artifact_sha256}
        is_duplicate = bool(report.artifact_sha256 and report.artifact_sha256 in prior_hashes)
        return {
            "report": report.to_dict(),
            "is_duplicate": is_duplicate,
        }

    def import_response(
        self,
        run_id: str,
        raw_text: str,
        import_mode: str = "auto",
        human_minutes: float = 0.0,
        api_cost_usd: float = 0.0,
        block_index: int | None = None,
        author_worker: str | None = None,
    ) -> dict[str, Any]:
        with self._run_lock(run_id):
            state = self.load_state(run_id)
            if state.status not in {"awaiting_response", "escalated"}:
                raise StateTransitionError(
                    f"Cannot import into run `{run_id}` in status `{state.status}`. "
                    "Attempts are immutable once imported. Verify the current attempt or prepare a repair/transport retry first."
                )
            spec = self.load_spec(Path(state.task_spec_path))
            run_dir = safe_resolve_under(self.runs_dir, state.run_id)
            attempt = state.attempts[-1]

            if attempt.extracted_artifact_file is not None:
                raise StateTransitionError(
                    f"Attempt #{attempt.attempt_number} already has an immutable imported artifact "
                    f"({attempt.extracted_artifact_file}). Verify it or create a new attempt."
                )

            report: ExtractionReport = extract_artifact(
                raw_text, spec.output_format, mode=import_mode, block_index=block_index
            )

            if not report.success or report.artifact_text is None or report.artifact_sha256 is None:
                # Transport failure: record diagnostics without consuming implementation retries
                attempt.transport_failed = True
                attempt.extraction_warnings = list(report.warnings)
                attempt.notes = report.error_message
                state.transport_retries_used += 1
                state.status = "blocked"
                self._save_state_atomic(state)
                append_event(
                    self.ledger_path,
                    "transport_extraction_failed",
                    {
                        "run_id": state.run_id,
                        "attempt": attempt.attempt_number,
                        "error": report.error_message,
                    },
                )
                raise OrchestratorError(
                    f"Transport extraction failed (implementation retry NOT consumed): {report.error_message}"
                )

            # Duplicate response detection across all prior attempts
            for prior in state.attempts:
                if prior.artifact_sha256 and prior.artifact_sha256 == report.artifact_sha256:
                    raise DuplicateArtifactError(
                        f"Duplicate artifact detected (SHA-256 {report.artifact_sha256[:12]} matches "
                        f"attempt #{prior.attempt_number}). Import rejected so no retry or duplicate human time is consumed."
                    )

            raw_file = run_dir / f"attempt_{attempt.attempt_number:02d}_raw_response.txt"
            raw_file.write_text(raw_text, encoding="utf-8")
            artifact_name = f"attempt_{attempt.attempt_number:02d}_{spec.output_filename}"
            artifact_path = safe_resolve_under(run_dir, artifact_name)
            artifact_path.write_text(report.artifact_text + "\n", encoding="utf-8")

            attempt.raw_response_file = raw_file.name
            attempt.extracted_artifact_file = artifact_path.name
            attempt.artifact_sha256 = report.artifact_sha256
            attempt.import_mode = report.mode_used
            attempt.extraction_warnings = list(report.warnings)
            if author_worker:
                attempt.author_worker = author_worker
            attempt.human_minutes = float(human_minutes)
            attempt.api_cost_usd = float(api_cost_usd)
            state.total_human_minutes += float(human_minutes)
            state.total_api_cost_usd += float(api_cost_usd)
            state.status = "artifact_imported"

            self._save_state_atomic(state)
            append_event(
                self.ledger_path,
                "response_imported",
                {
                    "run_id": state.run_id,
                    "attempt": attempt.attempt_number,
                    "artifact": artifact_path.name,
                    "sha256": report.artifact_sha256,
                    "mode": report.mode_used,
                    "corruption_suspected": report.corruption_suspected,
                    "human_minutes": human_minutes,
                },
            )
            return {
                "state": state.to_dict(),
                "artifact_path": str(artifact_path),
                "extraction": report.to_dict(),
                "next_action": self.describe_next_action(state),
            }

    def verify_run(self, run_id: str, sandbox_mode: str = "subprocess") -> dict[str, Any]:
        with self._run_lock(run_id):
            state = self.load_state(run_id)
            if state.status != "artifact_imported":
                raise StateTransitionError(
                    f"Cannot verify run `{run_id}` in status `{state.status}`. "
                    "Import a new artifact before running verification."
                )
            spec_path = Path(state.task_spec_path)
            spec = self.load_spec(spec_path)
            run_dir = safe_resolve_under(self.runs_dir, state.run_id)
            attempt = state.attempts[-1]
            if not attempt.extracted_artifact_file:
                raise StateTransitionError("No imported artifact found for the latest attempt.")

            artifact_path = safe_resolve_under(run_dir, attempt.extracted_artifact_file)
            current_hash = compute_sha256(artifact_path.read_text(encoding="utf-8").rstrip("\n"))
            if attempt.artifact_sha256 and current_hash != attempt.artifact_sha256:
                raise StateTransitionError(
                    "Artifact file on disk was modified after import (SHA-256 mismatch). "
                    "Re-import the updated file as a new attempt to preserve audit integrity."
                )

            checks = verify_artifact(spec, artifact_path, spec_path.parent, sandbox_mode=sandbox_mode)
            attempt.checks = checks
            all_passed = all(c.status == "passed" for c in checks)
            attempt.verified = all_passed

            # Distinguish transport corruption from model implementation failures
            is_transport_corruption = (
                not all_passed
                and any(c.category == "markdown_corruption_or_syntax" for c in checks)
                and bool(attempt.extraction_warnings)
            )
            if is_transport_corruption:
                attempt.transport_failed = True
                state.transport_retries_used += 1
            elif not all_passed:
                state.implementation_retries_used += 1

            state.status = "verified" if all_passed else "verification_failed"
            self._save_state_atomic(state)
            append_event(
                self.ledger_path,
                "attempt_verified",
                {
                    "run_id": state.run_id,
                    "attempt": attempt.attempt_number,
                    "passed": all_passed,
                    "transport_failed": attempt.transport_failed,
                    "sandbox_mode": sandbox_mode,
                    "checks": [c.to_dict() for c in checks],
                },
            )
            return {
                "state": state.to_dict(),
                "passed": all_passed,
                "checks": [c.to_dict() for c in checks],
                "artifact_path": str(artifact_path),
                "next_action": self.describe_next_action(state),
            }

    def repair_run(self, run_id: str, worker: str | None = None, transport_only: bool = False) -> dict[str, Any]:
        with self._run_lock(run_id):
            state = self.load_state(run_id)
            if state.status not in {"verification_failed", "blocked"}:
                raise StateTransitionError(
                    f"Cannot prepare repair/retry for run `{run_id}` in status `{state.status}`. "
                    "Verify the current artifact first before repairing or escalating."
                )
            spec = self.load_spec(Path(state.task_spec_path))
            run_dir = safe_resolve_under(self.runs_dir, state.run_id)
            prev = state.attempts[-1]
            next_num = prev.attempt_number + 1

            if transport_only or prev.transport_failed:
                # Re-use the same worker and original/previous prompt without escalating
                next_worker = worker or state.active_worker
                prompt_text = build_worker_prompt(spec, next_worker)
                prompt_file = run_dir / f"attempt_{next_num:02d}_transport_retry_prompt.md"
                prompt_file.write_text(prompt_text, encoding="utf-8")
                escalating = False
                note = "Transport/formatting retry (does not consume implementation retry cap)."
            else:
                escalating = state.implementation_retries_used >= spec.budget.max_retries
                next_worker = worker or (spec.escalation_worker if escalating else state.active_worker)
                prev_artifact_text = ""
                if prev.extracted_artifact_file:
                    prev_artifact_text = safe_resolve_under(
                        run_dir, prev.extracted_artifact_file
                    ).read_text(encoding="utf-8")
                prompt_text = build_repair_prompt(
                    spec, next_worker, prev.attempt_number, prev.checks, prev_artifact_text
                )
                prompt_file = run_dir / f"attempt_{next_num:02d}_repair_prompt.md"
                prompt_file.write_text(prompt_text, encoding="utf-8")
                note = (
                    f"Escalated after {state.implementation_retries_used} failed implementation attempts."
                    if escalating
                    else "Implementation repair attempt."
                )

            state.active_worker = next_worker
            state.status = "escalated" if escalating else "awaiting_response"
            state.attempts.append(
                AttemptRecord(
                    attempt_number=next_num,
                    worker=next_worker,
                    author_worker=next_worker,
                    prompt_file=prompt_file.name,
                    created_at_utc=utc_now_iso(),
                    notes=note,
                )
            )
            self._save_state_atomic(state)
            append_event(
                self.ledger_path,
                "repair_prepared",
                {
                    "run_id": state.run_id,
                    "attempt": next_num,
                    "worker": next_worker,
                    "escalated": escalating,
                    "transport_only": bool(transport_only or prev.transport_failed),
                },
            )
            return {
                "state": state.to_dict(),
                "escalated": escalating,
                "prompt_file": str(prompt_file),
                "prompt_text": prompt_text,
                "next_action": self.describe_next_action(state),
            }

    def approve_run(self, run_id: str) -> dict[str, Any]:
        with self._run_lock(run_id):
            state = self.load_state(run_id)
            if state.status != "verified":
                raise StateTransitionError(
                    f"Cannot approve run `{run_id}` in status `{state.status}`. "
                    "Only verified artifacts can be approved."
                )
            spec = self.load_spec(Path(state.task_spec_path))
            run_dir = safe_resolve_under(self.runs_dir, state.run_id)
            attempt = state.attempts[-1]
            if attempt.verified is not True or not attempt.extracted_artifact_file:
                raise StateTransitionError("Latest attempt is not verified.")

            src = safe_resolve_under(run_dir, attempt.extracted_artifact_file)
            current_hash = compute_sha256(src.read_text(encoding="utf-8").rstrip("\n"))
            if attempt.artifact_sha256 and current_hash != attempt.artifact_sha256:
                raise StateTransitionError(
                    "Verification invalidated: artifact changed on disk since verification."
                )

            approved_dir = safe_resolve_under(self.runs_dir, "approved")
            approved_dir.mkdir(parents=True, exist_ok=True)
            dest = safe_resolve_under(approved_dir, f"{state.run_id}_{spec.output_filename}")
            shutil.copy2(src, dest)

            state.status = "approved"
            state.approved_artifact = str(dest)
            state.approved_artifact_sha256 = current_hash
            state.approved_author_worker = attempt.author_worker
            self._save_state_atomic(state)

            # Write provenance manifest beside approved artifact
            manifest_path = dest.with_suffix(dest.suffix + ".provenance.json")
            manifest_path.write_text(
                json.dumps(
                    {
                        "run_id": state.run_id,
                        "task_id": state.task_id,
                        "run_kind": state.run_kind,
                        "approved_at_utc": state.updated_at_utc,
                        "artifact_sha256": current_hash,
                        "origin_worker": state.origin_worker,
                        "approved_author_worker": attempt.author_worker,
                        "attempt_number": attempt.attempt_number,
                        "checks": [c.to_dict() for c in attempt.checks],
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            append_event(
                self.ledger_path,
                "deliverable_approved",
                {
                    "run_id": state.run_id,
                    "approved_artifact": str(dest),
                    "sha256": current_hash,
                    "author_worker": attempt.author_worker,
                },
            )
            return {
                "state": state.to_dict(),
                "approved_artifact": str(dest),
                "provenance_file": str(manifest_path),
            }

    def cancel_run(self, run_id: str, reason: str = "Cancelled by user") -> dict[str, Any]:
        with self._run_lock(run_id):
            state = self.load_state(run_id)
            if state.status == "approved":
                raise StateTransitionError("Cannot cancel an already approved run.")
            state.status = "cancelled"
            state.cancel_reason = reason
            self._save_state_atomic(state)
            append_event(
                self.ledger_path,
                "run_cancelled",
                {"run_id": state.run_id, "reason": reason},
            )
            return {"state": state.to_dict()}

    def run_api_attempt(
        self,
        run_id: str,
        model: str,
        base_url: str,
        api_key_env: str = "AI_ORCHESTRATOR_API_KEY",
        estimated_cost_usd: float = 0.0,
        input_price_per_m: float = 0.0,
        output_price_per_m: float = 0.0,
        approve_spend: bool = False,
    ) -> dict[str, Any]:
        state = self.load_state(run_id)
        if state.status not in {"awaiting_response", "escalated"}:
            raise StateTransitionError(f"Run `{run_id}` is not awaiting a worker response.")
        spec = self.load_spec(Path(state.task_spec_path))
        check_spend_limit(
            current_spend_usd=state.total_api_cost_usd,
            estimated_call_usd=float(estimated_cost_usd),
            max_cost_usd=spec.budget.max_cost_usd,
            require_approval_above_usd=spec.budget.require_approval_above_usd,
            approved=bool(approve_spend),
        )
        run_dir = safe_resolve_under(self.runs_dir, state.run_id)
        prompt_text = safe_resolve_under(run_dir, state.attempts[-1].prompt_file).read_text(
            encoding="utf-8"
        )
        adapter = OpenAICompatAdapter(
            model=model,
            base_url=base_url,
            api_key_env=api_key_env,
            input_price_per_m=input_price_per_m,
            output_price_per_m=output_price_per_m,
        )
        resp = adapter.execute(prompt_text)
        return self.import_response(
            run_id=run_id,
            raw_text=resp.raw_text,
            import_mode="auto",
            human_minutes=0.0,
            api_cost_usd=resp.api_cost_usd,
            author_worker=resp.worker,
        )

    # ------------------------------------------------------------------
    # Inspection, Diff, Export, Tasks, Providers, Doctor
    # ------------------------------------------------------------------
    def describe_next_action(self, state: RunState) -> str:
        latest = state.attempts[-1] if state.attempts else None
        if state.status in {"awaiting_response", "escalated"}:
            return (
                f"Copy attempt #{latest.attempt_number} prompt to {state.active_worker} "
                "and import the response."
            )
        if state.status == "artifact_imported":
            return f"Run deterministic verification on attempt #{latest.attempt_number}."
        if state.status == "verification_failed":
            if latest and latest.transport_failed:
                return "Transport/formatting corruption suspected. Retry import cleanly (does not consume model retry)."
            return "Review failed checks and generate a repair prompt (or escalate)."
        if state.status == "blocked":
            return "Extraction failed. Re-import via Raw/File upload mode or start a transport retry."
        if state.status == "verified":
            return f"Inspect attempt #{latest.attempt_number} artifact and approve deliverable."
        if state.status == "approved":
            return "Deliverable approved. Export or review provenance."
        return f"Run is {state.status}."

    def list_runs(self) -> list[dict[str, Any]]:
        if not self.runs_dir.exists():
            return []
        items: list[dict[str, Any]] = []
        for sf in sorted(self.runs_dir.glob("*/state.json"), reverse=True):
            try:
                st = RunState.from_dict(json.loads(sf.read_text(encoding="utf-8")))
                d = st.to_dict()
                d["next_action"] = self.describe_next_action(st)
                items.append(d)
            except (ValueError, KeyError, json.JSONDecodeError):
                continue
        items.sort(key=lambda x: x.get("updated_at_utc", ""), reverse=True)
        return items

    def get_run_detail(self, run_id: str) -> dict[str, Any]:
        state = self.load_state(run_id)
        spec_path = Path(state.task_spec_path)
        spec = self.load_spec(spec_path).to_dict() if spec_path.exists() else {}
        run_dir = safe_resolve_under(self.runs_dir, state.run_id)
        latest = state.attempts[-1] if state.attempts else None

        prompt_text = ""
        artifact_text = ""
        if latest:
            pf = safe_resolve_under(run_dir, latest.prompt_file)
            if pf.exists():
                prompt_text = pf.read_text(encoding="utf-8")
            if latest.extracted_artifact_file:
                af = safe_resolve_under(run_dir, latest.extracted_artifact_file)
                if af.exists():
                    artifact_text = af.read_text(encoding="utf-8")

        return {
            "state": state.to_dict(),
            "spec": spec,
            "prompt_text": prompt_text,
            "artifact_text": artifact_text,
            "next_action": self.describe_next_action(state),
        }

    def diff_attempts(self, run_id: str, attempt_a: int, attempt_b: int) -> str:
        state = self.load_state(run_id)
        run_dir = safe_resolve_under(self.runs_dir, state.run_id)
        by_num = {a.attempt_number: a for a in state.attempts}
        if attempt_a not in by_num or attempt_b not in by_num:
            raise OrchestratorError(f"Attempt numbers must exist in run `{run_id}`.")
        a_rec, b_rec = by_num[attempt_a], by_num[attempt_b]
        if not a_rec.extracted_artifact_file or not b_rec.extracted_artifact_file:
            raise OrchestratorError("Both attempts must have imported artifacts to diff.")
        text_a = safe_resolve_under(run_dir, a_rec.extracted_artifact_file).read_text(encoding="utf-8")
        text_b = safe_resolve_under(run_dir, b_rec.extracted_artifact_file).read_text(encoding="utf-8")
        diff_lines = difflib.unified_diff(
            text_a.splitlines(keepends=True),
            text_b.splitlines(keepends=True),
            fromfile=f"attempt_{attempt_a:02d}_{a_rec.extracted_artifact_file}",
            tofile=f"attempt_{attempt_b:02d}_{b_rec.extracted_artifact_file}",
        )
        return "".join(diff_lines) or "(No differences between attempts)"

    def export_approved(self, run_id: str, dest_dir: Path) -> dict[str, str]:
        state = self.load_state(run_id)
        if state.status != "approved" or not state.approved_artifact:
            raise StateTransitionError(f"Run `{run_id}` has no approved deliverable to export.")
        src = Path(state.approved_artifact)
        if not src.exists():
            raise OrchestratorError(f"Approved artifact missing at {src}")
        dest_dir.mkdir(parents=True, exist_ok=True)
        out_file = dest_dir / src.name
        shutil.copy2(src, out_file)
        prov_src = src.with_suffix(src.suffix + ".provenance.json")
        out_prov = ""
        if prov_src.exists():
            prov_dest = dest_dir / prov_src.name
            shutil.copy2(prov_src, prov_dest)
            out_prov = str(prov_dest)
        return {"artifact": str(out_file), "provenance": out_prov}

    def list_tasks(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        search_roots = [self.workspace_root / "examples", self.workspace_root / "tasks"]
        for root in search_roots:
            if not root.exists():
                continue
            for tf in sorted(root.rglob("task*.json")):
                try:
                    spec = self.load_spec(tf)
                    found.append({"path": str(tf), "spec": spec.to_dict()})
                except (ValueError, json.JSONDecodeError, OrchestratorError):
                    continue
        return found

    def create_task_file(self, spec_dict: dict[str, Any]) -> dict[str, Any]:
        spec = TaskSpec.from_dict(spec_dict)
        safe_id = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in spec.task_id)
        tasks_dir = self.workspace_root / "tasks" / safe_id
        tasks_dir.mkdir(parents=True, exist_ok=True)
        task_path = safe_resolve_under(tasks_dir, "task.json")
        task_path.write_text(json.dumps(spec.to_dict(), indent=2) + "\n", encoding="utf-8")
        return {"path": str(task_path), "spec": spec.to_dict()}

    def load_providers(self) -> list[dict[str, Any]]:
        if self.providers_path.exists():
            try:
                return json.loads(self.providers_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return list(DEFAULT_PROVIDERS)

    def save_providers(self, providers: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self.providers_path.parent.mkdir(parents=True, exist_ok=True)
        self.providers_path.write_text(json.dumps(providers, indent=2) + "\n", encoding="utf-8")
        return providers

    def get_report(
        self,
        hourly_rate: float = 25.0,
        include_kinds: tuple[str, ...] = ("real", "benchmark"),
    ) -> dict[str, Any]:
        return summarize_runs(self.runs_dir, hourly_rate, include_kinds=include_kinds)

    def run_doctor(self) -> dict[str, Any]:
        docker_info = detect_docker_sandbox()
        storage_bytes = 0
        if self.runs_dir.exists():
            for fp in self.runs_dir.rglob("*"):
                if fp.is_file():
                    storage_bytes += fp.stat().st_size
        return {
            "orchestrator_version": __version__,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "runs_dir": str(self.runs_dir),
            "storage_kb": round(storage_bytes / 1024.0, 2),
            "git_available": shutil.which("git") is not None,
            "sandbox": docker_info,
            "verifiers_supported": ["builtin", "json_keys", "regex_present", "regex_absent", "python_script"],
            "active_runs_count": len(self.list_runs()),
        }

    def _find_provider(self, worker_id: str) -> dict[str, Any] | None:
        for p in self.load_providers():
            if p.get("id") == worker_id:
                return p
        return None

    def auto_run(
        self,
        run_id: str,
        sandbox_mode: str = "subprocess",
        approve_spend: bool = False,
        auto_approve: bool = False,
        max_steps: int = 6,
        adapter_factory: Callable[[str, dict[str, Any] | None], Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an automated API/Ollama loop: execute -> import -> verify -> repair/escalate."""
        steps: list[dict[str, Any]] = []
        for step_idx in range(1, max_steps + 1):
            state = self.load_state(run_id)
            if state.status in {"verified", "approved", "cancelled"}:
                break

            if state.status in {"awaiting_response", "escalated"}:
                worker_id = state.active_worker
                provider = self._find_provider(worker_id)
                if adapter_factory is None:
                    if not provider or provider.get("mode") != "automated":
                        steps.append(
                            {
                                "step": step_idx,
                                "action": "handoff_to_manual",
                                "worker": worker_id,
                                "message": (
                                    f"Worker `{worker_id}` is manual web-GUI mode. "
                                    "Stopped cleanly for human copy-paste handoff."
                                ),
                            }
                        )
                        break
                    spec = self.load_spec(Path(state.task_spec_path))
                    est_cost = float(provider.get("input_price_per_m", 0.0) + provider.get("output_price_per_m", 0.0)) * 0.002
                    imp = self.run_api_attempt(
                        run_id=run_id,
                        model=str(provider.get("model", "")),
                        base_url=str(provider.get("base_url", "")),
                        api_key_env=str(provider.get("api_key_env", "AI_ORCHESTRATOR_API_KEY")),
                        estimated_cost_usd=est_cost,
                        input_price_per_m=float(provider.get("input_price_per_m", 0.0)),
                        output_price_per_m=float(provider.get("output_price_per_m", 0.0)),
                        approve_spend=approve_spend,
                    )
                else:
                    spec = self.load_spec(Path(state.task_spec_path))
                    run_dir = safe_resolve_under(self.runs_dir, state.run_id)
                    prompt_text = safe_resolve_under(run_dir, state.attempts[-1].prompt_file).read_text(
                        encoding="utf-8"
                    )
                    adapter = adapter_factory(worker_id, provider)
                    resp = adapter.execute(prompt_text)
                    check_spend_limit(
                        current_spend_usd=state.total_api_cost_usd,
                        estimated_call_usd=float(getattr(resp, "api_cost_usd", 0.0)),
                        max_cost_usd=spec.budget.max_cost_usd,
                        require_approval_above_usd=spec.budget.require_approval_above_usd,
                        approved=bool(approve_spend),
                    )
                    imp = self.import_response(
                        run_id=run_id,
                        raw_text=resp.raw_text,
                        import_mode="auto",
                        human_minutes=0.0,
                        api_cost_usd=float(getattr(resp, "api_cost_usd", 0.0)),
                        author_worker=getattr(resp, "worker", worker_id),
                    )
                steps.append(
                    {
                        "step": step_idx,
                        "action": "imported",
                        "worker": worker_id,
                        "attempt": imp["state"]["attempts"][-1]["attempt_number"],
                    }
                )
                self.event_bus.publish("auto_run_step", steps[-1])

            state = self.load_state(run_id)
            if state.status == "artifact_imported":
                ver = self.verify_run(run_id=run_id, sandbox_mode=sandbox_mode)
                steps.append(
                    {
                        "step": step_idx,
                        "action": "verified",
                        "passed": ver["passed"],
                        "attempt": ver["state"]["attempts"][-1]["attempt_number"],
                    }
                )
                self.event_bus.publish("auto_run_step", steps[-1])
                if ver["passed"]:
                    if auto_approve:
                        self.approve_run(run_id=run_id)
                        steps.append({"step": step_idx, "action": "approved"})
                    break

                # Failed verification -> prepare repair or escalate
                rep = self.repair_run(run_id=run_id)
                next_worker = rep["state"]["active_worker"]
                steps.append(
                    {
                        "step": step_idx,
                        "action": "escalated" if rep["escalated"] else "repair_prepared",
                        "worker": next_worker,
                        "attempt": rep["state"]["attempts"][-1]["attempt_number"],
                    }
                )
                self.event_bus.publish("auto_run_step", steps[-1])
                # If escalated/switched to manual worker (and no mock factory), stop cleanly for human
                next_provider = self._find_provider(next_worker)
                if adapter_factory is None and (not next_provider or next_provider.get("mode") != "automated"):
                    break
            else:
                break

        final_state = self.load_state(run_id)
        return {
            "state": final_state.to_dict(),
            "steps": steps,
            "next_action": self.describe_next_action(final_state),
        }

    def load_priors(self) -> dict[str, Any]:
        return load_priors(self.runs_dir)

    def save_priors(self, catalog: dict[str, Any]) -> dict[str, Any]:
        saved = save_priors(self.runs_dir, catalog)
        self.event_bus.publish("priors_updated", {"as_of": saved.get("as_of", "")})
        return saved

    def get_recommendations(
        self,
        domain: str = "general",
        max_cost_usd: float = 0.0,
        hourly_rate: float = 25.0,
        include_kinds: tuple[str, ...] = ("real", "benchmark"),
        prefer_automated: bool = False,
        cost_tier_filter: str = "all",
        goal: str = "balanced",
        top_k: int = 16,
    ) -> dict[str, Any]:
        return recommend_models(
            runs_dir=self.runs_dir,
            domain=domain,
            max_cost_usd=max_cost_usd,
            hourly_rate=hourly_rate,
            include_kinds=include_kinds,
            prefer_automated=prefer_automated,
            cost_tier_filter=cost_tier_filter,
            goal=goal,
            top_k=top_k,
        )

    def start_interactive_demo(self) -> dict[str, Any]:
        """Create a safe 30-second guided demo run with pre-loaded sample output for beginners."""
        candidates = [
            self.workspace_root / "examples" / "python_unit_test_task",
            self.workspace_root / "examples" / "sql_query_validation",
            self.workspace_root / "examples" / "microecon_cobb_douglas",
        ]
        chosen = next((c for c in candidates if (c / "task.json").exists()), None)
        if chosen is None:
            raise OrchestratorError("No built-in example task found for interactive demo.")
        rid = f"demo-tour-{int(time.time())}"
        prep = self.prepare_run(
            task_path=chosen / "task.json",
            run_id=rid,
            worker="manual_gui:deepseek-v3",
            run_kind="demo",
        )
        sample_file = chosen / "sample_worker_output.txt"
        sample_output = sample_file.read_text(encoding="utf-8") if sample_file.exists() else ""
        prep["sample_output"] = sample_output
        return prep

    def run_benchmark_suite(
        self,
        workers: list[str],
        task_paths: list[Path] | None = None,
        sandbox_mode: str = "subprocess",
        approve_spend: bool = False,
        adapter_factory: Callable[[str, dict[str, Any] | None], Any] | None = None,
    ) -> dict[str, Any]:
        """Run our standardized ai-orchestrator Benchmark Suite across one or more models."""
        if not workers:
            raise ValueError("Provide at least one worker ID to benchmark.")
        if task_paths is None:
            ex_dir = self.workspace_root / "examples"
            task_paths = sorted(ex_dir.glob("*/task.json")) if ex_dir.exists() else []
        if not task_paths:
            raise OrchestratorError("No benchmark task.json files found under examples/.")

        ts = int(time.time())
        results: list[dict[str, Any]] = []
        for w_idx, worker_id in enumerate(workers):
            provider = self._find_provider(worker_id)
            is_auto = adapter_factory is not None or bool(provider and provider.get("mode") == "automated")
            for t_idx, tpath in enumerate(task_paths):
                spec = self.load_spec(tpath)
                rid = f"bench-{spec.task_id[:14]}-{w_idx + 1}-{t_idx + 1}-{ts}"
                self.prepare_run(task_path=tpath, run_id=rid, worker=worker_id, run_kind="benchmark")
                if is_auto:
                    out = self.auto_run(
                        run_id=rid,
                        sandbox_mode=sandbox_mode,
                        approve_spend=approve_spend,
                        auto_approve=True,
                        adapter_factory=adapter_factory,
                    )
                    st = out["state"]
                    results.append(
                        {
                            "run_id": rid,
                            "worker": worker_id,
                            "task_id": spec.task_id,
                            "domain": spec.domain,
                            "mode": "automated",
                            "status": st["status"],
                            "attempts": len(st["attempts"]),
                        }
                    )
                else:
                    results.append(
                        {
                            "run_id": rid,
                            "worker": worker_id,
                            "task_id": spec.task_id,
                            "domain": spec.domain,
                            "mode": "manual_staged",
                            "status": "awaiting_response",
                            "attempts": 1,
                        }
                    )

        report = self.get_report(include_kinds=("real", "benchmark"))
        rec = self.get_recommendations(domain="coding", include_kinds=("real", "benchmark"))
        return {
            "suite_version": "ai-orch-bench-v1",
            "tasks_count": len(task_paths),
            "workers": workers,
            "runs": results,
            "report": report,
            "quadrant_summary": {
                "recommended_primary": rec["recommended_primary"],
                "recommended_primary_quadrant": rec["recommended_primary_quadrant"],
                "recommended_escalation": rec["recommended_escalation"],
            },
        }
