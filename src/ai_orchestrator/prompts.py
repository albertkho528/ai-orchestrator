"""Deterministic prompt compilers for initial worker handoffs, transport retries, and bounded repair loops."""

from __future__ import annotations

from ai_orchestrator.models import CheckResult, TaskSpec
from ai_orchestrator.security import redact_secrets


def build_worker_prompt(spec: TaskSpec, worker_label: str) -> str:
    """Compile a clean, self-contained prompt optimized to avoid consumer web-UI Markdown corruption."""
    criteria_lines = "\n".join(f"- {c}" for c in spec.acceptance_criteria)
    constraint_lines = (
        "\n".join(f"- {c}" for c in spec.constraints) if spec.constraints else "- None specified."
    )
    fence_lang = {
        "python_module": "python",
        "json": "json",
        "markdown": "markdown",
    }.get(spec.output_format, "")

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

# Strict Output Packaging Rules (CRITICAL)
1. Return the COMPLETE deliverable inside ONE single fenced code block (```{fence_lang} ... ```).
2. Do NOT split the code into multiple blocks, do NOT insert explanatory prose inside the code block, and do NOT use placeholders such as `# TODO`, `...`, or `# rest of code unchanged`.
3. Use standard ASCII quotes and 4-space indentation for Python.
4. Do NOT include secrets, network calls, or destructive filesystem commands.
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
        f"- [{c.category}/{c.kind}] {c.name}: {c.message}"
        + (f" ({c.file_line})" if c.file_line else "")
        for c in failed_checks
        if c.status == "failed"
    )
    fence_lang = {
        "python_module": "python",
        "json": "json",
        "markdown": "markdown",
    }.get(spec.output_format, "")

    prompt = f"""You are repairing attempt #{attempt_number} for task `{spec.task_id}` ({worker_label}).

# Failing Deterministic Checks
{failures_text}

# Previous Artifact (Untrusted Draft)
```{fence_lang}
{previous_artifact}
```

# Repair Instructions
1. Fix every failing check listed above while preserving all passing acceptance criteria.
2. Return the COMPLETE updated `{spec.output_filename}` inside ONE single fenced code block (```{fence_lang} ... ```) — not a partial diff.
3. Use standard ASCII quotes and exact 4-space indentation.
"""
    return redact_secrets(prompt)
