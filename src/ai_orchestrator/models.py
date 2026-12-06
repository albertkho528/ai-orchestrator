"""Core data models for task specifications, immutable attempts, verification, and providers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

VALID_RUN_STATUSES = frozenset(
    {
        "awaiting_response",
        "artifact_imported",
        "verification_failed",
        "verified",
        "approved",
        "escalated",
        "cancelled",
        "blocked",
    }
)

VALID_RUN_KINDS = frozenset({"real", "demo", "test", "benchmark"})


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

    kind: str  # "json_keys" | "regex_present" | "regex_absent" | "python_script"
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
    """Domain-agnostic specification for a single verifiable unit of work (v0.1.0 compatible)."""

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
    reference_files: list[str] = field(default_factory=list)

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
            "reference_files": list(self.reference_files),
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
            reference_files=[str(x) for x in data.get("reference_files", [])],
        )


@dataclass
class CheckResult:
    """Outcome of a single deterministic verifier check (supports passed/failed/skipped)."""

    name: str
    kind: str
    passed: bool
    message: str
    status: str = ""  # "passed" | "failed" | "skipped"
    category: str = "general"
    file_line: str = ""
    raw_output: str = ""
    recommended_action: str = ""

    def __post_init__(self) -> None:
        if not self.status:
            self.status = "passed" if self.passed else "failed"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CheckResult":
        passed = bool(data["passed"])
        return cls(
            name=str(data["name"]),
            kind=str(data["kind"]),
            passed=passed,
            message=str(data["message"]),
            status=str(data.get("status", "passed" if passed else "failed")),
            category=str(data.get("category", "general")),
            file_line=str(data.get("file_line", "")),
            raw_output=str(data.get("raw_output", "")),
            recommended_action=str(data.get("recommended_action", "")),
        )


@dataclass
class AttemptRecord:
    """Immutable audit record for a single worker execution attempt."""

    attempt_number: int
    worker: str
    prompt_file: str
    author_worker: str = ""
    raw_response_file: str | None = None
    extracted_artifact_file: str | None = None
    artifact_sha256: str | None = None
    import_mode: str = "auto"
    extraction_warnings: list[str] = field(default_factory=list)
    transport_failed: bool = False
    verified: bool | None = None
    checks: list[CheckResult] = field(default_factory=list)
    api_cost_usd: float = 0.0
    human_minutes: float = 0.0
    created_at_utc: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.author_worker:
            self.author_worker = self.worker

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_number": self.attempt_number,
            "worker": self.worker,
            "author_worker": self.author_worker,
            "prompt_file": self.prompt_file,
            "raw_response_file": self.raw_response_file,
            "extracted_artifact_file": self.extracted_artifact_file,
            "artifact_sha256": self.artifact_sha256,
            "import_mode": self.import_mode,
            "extraction_warnings": list(self.extraction_warnings),
            "transport_failed": self.transport_failed,
            "verified": self.verified,
            "checks": [c.to_dict() for c in self.checks],
            "api_cost_usd": round(self.api_cost_usd, 6),
            "human_minutes": round(self.human_minutes, 2),
            "created_at_utc": self.created_at_utc,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AttemptRecord":
        worker = str(data["worker"])
        return cls(
            attempt_number=int(data["attempt_number"]),
            worker=worker,
            author_worker=str(data.get("author_worker", worker)),
            prompt_file=str(data["prompt_file"]),
            raw_response_file=data.get("raw_response_file"),
            extracted_artifact_file=data.get("extracted_artifact_file"),
            artifact_sha256=data.get("artifact_sha256"),
            import_mode=str(data.get("import_mode", "auto")),
            extraction_warnings=[str(w) for w in data.get("extraction_warnings", [])],
            transport_failed=bool(data.get("transport_failed", False)),
            verified=data.get("verified"),
            checks=[CheckResult.from_dict(c) for c in data.get("checks", [])],
            api_cost_usd=float(data.get("api_cost_usd", 0.0)),
            human_minutes=float(data.get("human_minutes", 0.0)),
            created_at_utc=str(data.get("created_at_utc", "")),
            notes=str(data.get("notes", "")),
        )


@dataclass
class RunState:
    """Persistent state of an orchestrated task run with explicit state-machine fields."""

    run_id: str
    task_id: str
    task_spec_path: str
    status: str
    active_worker: str
    origin_worker: str = ""
    run_kind: str = "real"  # "real" | "demo" | "test" | "benchmark"
    attempts: list[AttemptRecord] = field(default_factory=list)
    approved_artifact: str | None = None
    approved_artifact_sha256: str | None = None
    approved_author_worker: str | None = None
    implementation_retries_used: int = 0
    transport_retries_used: int = 0
    total_api_cost_usd: float = 0.0
    total_human_minutes: float = 0.0
    created_at_utc: str = ""
    updated_at_utc: str = ""
    cancel_reason: str = ""
    schema_version: int = 2

    def __post_init__(self) -> None:
        if not self.origin_worker:
            self.origin_worker = self.active_worker
        if self.status == "failed_verification":
            self.status = "verification_failed"
        if self.status not in VALID_RUN_STATUSES:
            raise ValueError(f"Invalid run status: {self.status!r}")
        if self.run_kind not in VALID_RUN_KINDS:
            raise ValueError(f"Invalid run_kind: {self.run_kind!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "task_id": self.task_id,
            "task_spec_path": self.task_spec_path,
            "status": self.status,
            "run_kind": self.run_kind,
            "origin_worker": self.origin_worker,
            "active_worker": self.active_worker,
            "attempts": [a.to_dict() for a in self.attempts],
            "approved_artifact": self.approved_artifact,
            "approved_artifact_sha256": self.approved_artifact_sha256,
            "approved_author_worker": self.approved_author_worker,
            "implementation_retries_used": self.implementation_retries_used,
            "transport_retries_used": self.transport_retries_used,
            "total_api_cost_usd": round(self.total_api_cost_usd, 6),
            "total_human_minutes": round(self.total_human_minutes, 2),
            "created_at_utc": self.created_at_utc,
            "updated_at_utc": self.updated_at_utc,
            "cancel_reason": self.cancel_reason,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunState":
        active_worker = str(data["active_worker"])
        attempts = [AttemptRecord.from_dict(a) for a in data.get("attempts", [])]
        # Backward compatibility with v0.1.0 state.json
        status = str(data["status"])
        if status == "failed_verification":
            status = "verification_failed"
        elif status == "initialized":
            status = "awaiting_response"
        impl_retries = int(
            data.get(
                "implementation_retries_used",
                max(0, sum(1 for a in attempts if a.verified is False and not a.transport_failed)),
            )
        )
        return cls(
            run_id=str(data["run_id"]),
            task_id=str(data["task_id"]),
            task_spec_path=str(data["task_spec_path"]),
            status=status,
            active_worker=active_worker,
            origin_worker=str(data.get("origin_worker", active_worker)),
            run_kind=str(data.get("run_kind", "real")),
            attempts=attempts,
            approved_artifact=data.get("approved_artifact"),
            approved_artifact_sha256=data.get("approved_artifact_sha256"),
            approved_author_worker=data.get("approved_author_worker"),
            implementation_retries_used=impl_retries,
            transport_retries_used=int(data.get("transport_retries_used", 0)),
            total_api_cost_usd=float(data.get("total_api_cost_usd", 0.0)),
            total_human_minutes=float(data.get("total_human_minutes", 0.0)),
            created_at_utc=str(data.get("created_at_utc", "")),
            updated_at_utc=str(data.get("updated_at_utc", "")),
            cancel_reason=str(data.get("cancel_reason", "")),
            schema_version=int(data.get("schema_version", 2)),
        )


DEFAULT_PROVIDERS: list[dict[str, Any]] = [
    {
        "id": "manual_gui:deepseek-free",
        "label": "DeepSeek Web (Free)",
        "connection_type": "manual_gui",
        "mode": "manual",
        "url": "https://chat.deepseek.com",
        "base_url": "",
        "model": "deepseek-chat",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "manual_config",
        "capabilities": ["coding", "math", "general"],
        "notes": "Free consumer web chat. Use the Copy Code button or download file to avoid Markdown corruption.",
    },
    {
        "id": "manual_gui:gemini-4-neon",
        "label": "Gemini Web (Gemini 4 Neon)",
        "connection_type": "manual_gui",
        "mode": "manual",
        "url": "https://gemini.google.com",
        "base_url": "",
        "model": "gemini-4-neon",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "subscription_included",
        "capabilities": ["architecture", "coding", "debugging", "review"],
        "notes": "Existing subscription access. Recommended for escalation and complex debugging.",
    },
    {
        "id": "manual_gui:chatgpt-plus",
        "label": "ChatGPT Plus Web",
        "connection_type": "manual_gui",
        "mode": "manual",
        "url": "https://chatgpt.com",
        "base_url": "",
        "model": "gpt-6.x",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "subscription_included",
        "capabilities": ["architecture", "review", "academic"],
        "notes": "Existing subscription access. Best used for independent cross-vendor review.",
    },
    {
        "id": "manual_gui:qwen-free",
        "label": "Qwen Studio (Free)",
        "connection_type": "manual_gui",
        "mode": "manual",
        "url": "https://chat.qwen.ai",
        "base_url": "",
        "model": "qwen-web",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "manual_config",
        "capabilities": ["coding", "math", "general"],
        "notes": "Free web fallback when DeepSeek hits dynamic chat limits.",
    },
    {
        "id": "manual_gui:kimi-free",
        "label": "Kimi Web (Free)",
        "connection_type": "manual_gui",
        "mode": "manual",
        "url": "https://kimi.ai",
        "base_url": "",
        "model": "kimi-web",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "manual_config",
        "capabilities": ["long_context", "research", "general"],
        "notes": "Free web fallback for long-context reading.",
    },
    {
        "id": "openai_compat:deepseek-flash",
        "label": "DeepSeek API (V4.1-Flash)",
        "connection_type": "openai_compat",
        "mode": "automated",
        "url": "https://platform.deepseek.com",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-flash",
        "api_key_env": "DEEPSEEK_API_KEY",
        "input_price_per_m": 0.15,
        "output_price_per_m": 0.60,
        "pricing_source": "user_estimate_offpeak",
        "capabilities": ["coding", "math", "structured_output"],
        "notes": "Off-peak estimate ($0.15/$0.60 per 1M; 2x peak). Eliminates web-UI Markdown corruption.",
    },
    {
        "id": "openai_compat:openrouter-free",
        "label": "OpenRouter (:free models)",
        "connection_type": "openai_compat",
        "mode": "automated",
        "url": "https://openrouter.ai",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openrouter/free",
        "api_key_env": "OPENROUTER_API_KEY",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "manual_config",
        "capabilities": ["general", "coding"],
        "notes": "Free router (20 RPM / 50 RPD). Verify privacy policy before sending sensitive code.",
    },
    {
        "id": "openai_compat:ollama-local",
        "label": "Ollama Local (localhost:11434)",
        "connection_type": "openai_compat",
        "mode": "automated",
        "url": "http://127.0.0.1:11434",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5-coder:14b",
        "api_key_env": "",
        "input_price_per_m": 0.0,
        "output_price_per_m": 0.0,
        "pricing_source": "local_hardware",
        "capabilities": ["private", "offline", "coding"],
        "notes": "Requires 16 GB VRAM for 14B Q4 models; use 7B-8B if desktop RTX 5060 Ti is 8 GB.",
    },
]
