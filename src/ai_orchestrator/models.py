"""Core data models for declarative task specs, run states, budgets, and verification."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class BudgetPolicy:
    """Hard spending and retry guardrails for a task run."""

    max_retries: int = 2
    max_cost_usd: float = 0.0
    require_approval_above_usd: float = 0.05
    max_human_minutes: float = 30.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BudgetPolicy":
        return cls(
            max_retries=int(data.get("max_retries", 2)),
            max_cost_usd=float(data.get("max_cost_usd", 0.0)),
            require_approval_above_usd=float(data.get("require_approval_above_usd", 0.05)),
            max_human_minutes=float(data.get("max_human_minutes", 30.0)),
        )


@dataclass(frozen=True)
class VerifierConfig:
    """Declarative verification check attached to a task."""

    kind: str  # "json_keys", "regex_present", "regex_absent", "python_script"
    name: str
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VerifierConfig":
        return cls(
            kind=str(data["kind"]),
            name=str(data["name"]),
            params=dict(data.get("params", {})),
        )


@dataclass(frozen=True)
class TaskSpec:
    """Domain-agnostic specification for a single verifiable unit of work."""

    task_id: str
    title: str
    objective: str
    output_format: str  # "python_module" | "json" | "markdown"
    output_filename: str
    acceptance_criteria: list[str]
    instructions: str
    constraints: list[str] = field(default_factory=list)
    verifiers: list[VerifierConfig] = field(default_factory=list)
    budget: BudgetPolicy = field(default_factory=BudgetPolicy)
    default_worker: str = "manual_gui:deepseek-free"
    escalation_worker: str = "manual_gui:gemini-4-neon"
    domain: str = "general"

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "domain": self.domain,
            "objective": self.objective,
            "output_format": self.output_format,
            "output_filename": self.output_filename,
            "acceptance_criteria": list(self.acceptance_criteria),
            "instructions": self.instructions,
            "constraints": list(self.constraints),
            "verifiers": [v.to_dict() for v in self.verifiers],
            "budget": self.budget.to_dict(),
            "default_worker": self.default_worker,
            "escalation_worker": self.escalation_worker,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskSpec":
        required = (
            "task_id",
            "title",
            "objective",
            "output_format",
            "output_filename",
            "acceptance_criteria",
            "instructions",
        )
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError(f"TaskSpec missing required fields: {', '.join(missing)}")
        if data["output_format"] not in {"python_module", "json", "markdown"}:
            raise ValueError(f"Unsupported output_format: {data['output_format']}")
        return cls(
            task_id=str(data["task_id"]),
            title=str(data["title"]),
            domain=str(data.get("domain", "general")),
            objective=str(data["objective"]),
            output_format=str(data["output_format"]),
            output_filename=str(data["output_filename"]),
            acceptance_criteria=[str(x) for x in data["acceptance_criteria"]],
            instructions=str(data["instructions"]),
            constraints=[str(x) for x in data.get("constraints", [])],
            verifiers=[VerifierConfig.from_dict(v) for v in data.get("verifiers", [])],
            budget=BudgetPolicy.from_dict(data.get("budget", {})),
            default_worker=str(data.get("default_worker", "manual_gui:deepseek-free")),
            escalation_worker=str(data.get("escalation_worker", "manual_gui:gemini-4-neon")),
        )


@dataclass
class CheckResult:
    """Outcome of a single deterministic verifier check."""

    name: str
    kind: str
    passed: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CheckResult":
        return cls(
            name=str(data["name"]),
            kind=str(data["kind"]),
            passed=bool(data["passed"]),
            message=str(data["message"]),
        )


@dataclass
class AttemptRecord:
    """Audit record for a single worker execution and verification attempt."""

    attempt_number: int
    worker: str
    prompt_file: str
    raw_response_file: str | None = None
    extracted_artifact_file: str | None = None
    verified: bool | None = None
    checks: list[CheckResult] = field(default_factory=list)
    api_cost_usd: float = 0.0
    human_minutes: float = 0.0
    created_at_utc: str = ""
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_number": self.attempt_number,
            "worker": self.worker,
            "prompt_file": self.prompt_file,
            "raw_response_file": self.raw_response_file,
            "extracted_artifact_file": self.extracted_artifact_file,
            "verified": self.verified,
            "checks": [c.to_dict() for c in self.checks],
            "api_cost_usd": self.api_cost_usd,
            "human_minutes": self.human_minutes,
            "created_at_utc": self.created_at_utc,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AttemptRecord":
        return cls(
            attempt_number=int(data["attempt_number"]),
            worker=str(data["worker"]),
            prompt_file=str(data["prompt_file"]),
            raw_response_file=data.get("raw_response_file"),
            extracted_artifact_file=data.get("extracted_artifact_file"),
            verified=data.get("verified"),
            checks=[CheckResult.from_dict(c) for c in data.get("checks", [])],
            api_cost_usd=float(data.get("api_cost_usd", 0.0)),
            human_minutes=float(data.get("human_minutes", 0.0)),
            created_at_utc=str(data.get("created_at_utc", "")),
            notes=str(data.get("notes", "")),
        )


@dataclass
class RunState:
    """Persistent state of an orchestrated task run."""

    run_id: str
    task_id: str
    task_spec_path: str
    status: str  # "initialized" | "awaiting_response" | "failed_verification" | "verified" | "approved" | "escalated"
    active_worker: str
    attempts: list[AttemptRecord] = field(default_factory=list)
    approved_artifact: str | None = None
    total_api_cost_usd: float = 0.0
    total_human_minutes: float = 0.0
    created_at_utc: str = ""
    updated_at_utc: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "task_id": self.task_id,
            "task_spec_path": self.task_spec_path,
            "status": self.status,
            "active_worker": self.active_worker,
            "attempts": [a.to_dict() for a in self.attempts],
            "approved_artifact": self.approved_artifact,
            "total_api_cost_usd": round(self.total_api_cost_usd, 6),
            "total_human_minutes": round(self.total_human_minutes, 2),
            "created_at_utc": self.created_at_utc,
            "updated_at_utc": self.updated_at_utc,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunState":
        return cls(
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            task_spec_path=str(data["task_spec_path"]),
            status=str(data["status"]),
            active_worker=str(data["active_worker"]),
            attempts=[AttemptRecord.from_dict(a) for a in data.get("attempts", [])],
            approved_artifact=data.get("approved_artifact"),
            total_api_cost_usd=float(data.get("total_api_cost_usd", 0.0)),
            total_human_minutes=float(data.get("total_human_minutes", 0.0)),
            created_at_utc=str(data.get("created_at_utc", "")),
            updated_at_utc=str(data.get("updated_at_utc", "")),
        )
