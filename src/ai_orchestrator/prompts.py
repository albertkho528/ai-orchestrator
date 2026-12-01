"""Deterministic prompt compilers for initial worker handoffs and bounded repair loops."""

from __future__ import annotations

from ai_orchestrator.models import CheckResult, TaskSpec
from ai_orchestrator.security import BEGIN_MARKER, END_MARKER, redact_secrets


def build_worker_prompt(spec: TaskSpec, worker_label: str) -> str:
    """Compile a clean, self-contained prompt packet suitable for free web GUIs or APIs."""
    criteria_lines = "\n".join(f"- {c}" for c in spec.acceptance_criteria)
    constraint_lines = (
        "\n".join(f"- {c}" for c in spec.constraints) if spec.constraints else "- None specified."
    )

    prompt = f"""You are acting as an execution worker ({worker_label}) for task `{spec.task_id}`.

# Objective
{spec.objective}

# Required Deliverable
- Output format: `{spec.output_format}`
- Target filename: `{spec.output_filename}`

# Detailed Instructions
{spec.instructions}

# Constraints
{constraint_lines}

# Acceptance Criteria (Verified Automatically)
{criteria_lines}

# Strict Output Packaging Rules
1. Return ONLY the complete deliverable payload wrapped between the exact markers below.
2. Do not omit code with placeholders such as `# TODO` or `...`.
3. Do not include secrets, network calls, or destructive filesystem commands.

{BEGIN_MARKER}
<paste the complete {spec.output_format} content here>
{END_MARKER}
"""
    return redact_secrets(prompt)


def build_repair_prompt(
    spec: TaskSpec,
    worker_label: str,
    attempt_number: int,
    failed_checks: list[CheckResult],
    previous_artifact: str,
) -> str:
    """Compile a concise, failure-focused repair prompt without bloating context."""
    failures_text = "\n".join(
        f"- [{c.kind}] {c.name}: {c.message}" for c in failed_checks if not c.passed
    )
    prompt = f"""You are repairing attempt #{attempt_number} for task `{spec.task_id}` ({worker_label}).

# Failing Deterministic Checks
{failures_text}

# Previous Artifact (Untrusted Draft)
```
{previous_artifact}
```

# Repair Instructions
1. Fix every failing check listed above while preserving all passing acceptance criteria.
2. Return the COMPLETE updated `{spec.output_filename}` ({spec.output_format}) — not a partial diff.
3. Wrap the complete repaired output between the exact markers below.

{BEGIN_MARKER}
<paste the complete repaired {spec.output_format} content here>
{END_MARKER}
"""
    return redact_secrets(prompt)
