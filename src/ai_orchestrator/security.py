"""Security controls: path confinement, secret redaction, untrusted output extraction, and spend gates."""

from __future__ import annotations

import re
from pathlib import Path

BEGIN_MARKER = "<<<AI_ORCHESTRATOR_ARTIFACT_BEGIN>>>"
END_MARKER = "<<<AI_ORCHESTRATOR_ARTIFACT_END>>>"

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{12,}['\"]?"),
)


def safe_resolve_under(base_dir: Path, relative_name: str) -> Path:
    """Resolve `relative_name` strictly inside `base_dir`, blocking path traversal."""
    if not relative_name or relative_name.startswith("/") or relative_name.startswith("\\"):
        raise ValueError(f"Unsafe path (must be relative): {relative_name!r}")
    base = base_dir.resolve()
    target = (base / relative_name).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError(f"Path traversal blocked: {relative_name!r} escapes {base}") from exc
    return target


def redact_secrets(text: str) -> str:
    """Redact common API keys and secret assignments before writing logs or prompts."""
    redacted = text
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED_SECRET]", redacted)
    return redacted


def extract_untrusted_artifact(raw_response: str, output_format: str) -> str:
    """Extract the deliverable payload from a raw model response without executing it.

    Supports explicit orchestrator delimiters first, then fenced code blocks,
    and finally raw text for markdown/json if cleanly parseable.
    """
    if BEGIN_MARKER in raw_response and END_MARKER in raw_response:
        start = raw_response.index(BEGIN_MARKER) + len(BEGIN_MARKER)
        end = raw_response.index(END_MARKER, start)
        payload = raw_response[start:end].strip()
        return _strip_single_fence(payload)

    fenced = re.findall(r"```(?:[a-zA-Z0-9_+-]+)?\s*\n(.*?)```", raw_response, flags=re.DOTALL)
    if fenced:
        # Prefer the longest fenced block, which is typically the full artifact.
        return max(fenced, key=len).strip()

    if output_format == "markdown":
        return raw_response.strip()

    if output_format == "json":
        stripped = raw_response.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            return stripped

    raise ValueError(
        "Could not locate artifact payload. Wrap output between "
        f"{BEGIN_MARKER} and {END_MARKER} or inside a fenced code block."
    )


def _strip_single_fence(text: str) -> str:
    match = re.fullmatch(r"```(?:[a-zA-Z0-9_+-]+)?\s*\n(.*?)```", text, flags=re.DOTALL)
    return match.group(1).strip() if match else text


def check_spend_limit(
    current_spend_usd: float,
    estimated_call_usd: float,
    max_cost_usd: float,
    require_approval_above_usd: float,
    approved: bool = False,
) -> None:
    """Enforce hard budget caps and human approval thresholds before paid API calls."""
    projected = current_spend_usd + estimated_call_usd
    if projected > max_cost_usd + 1e-9:
        raise PermissionError(
            f"Budget cap exceeded: projected ${projected:.4f} > max_cost_usd ${max_cost_usd:.4f}."
        )
    if estimated_call_usd > require_approval_above_usd and not approved:
        raise PermissionError(
            f"Human approval required: estimated call ${estimated_call_usd:.4f} exceeds "
            f"threshold ${require_approval_above_usd:.4f}. Re-run with --approve-spend."
        )
