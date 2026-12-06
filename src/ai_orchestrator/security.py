"""Security controls: path confinement, secret redaction, spend gates, sandbox detection, and CSRF/Origin checks."""

from __future__ import annotations

import hmac
import re
import secrets
import shutil
import subprocess
from pathlib import Path
from typing import Any

BEGIN_MARKER = "<<<AI_ORCHESTRATOR_ARTIFACT_BEGIN>>>"
END_MARKER = "<<<AI_ORCHESTRATOR_ARTIFACT_END>>>"

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"or-[A-Za-z0-9_\-]{16,}"),
    re.compile(
        r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{12,}['\"]?"
    ),
)


def safe_resolve_under(base_dir: Path, relative_name: str) -> Path:
    """Resolve `relative_name` strictly inside `base_dir`, blocking path traversal."""
    if not relative_name or relative_name.startswith("/") or relative_name.startswith("\\"):
        raise ValueError(f"Unsafe path (must be relative): {relative_name!r}")
    if ":" in relative_name.split("/")[0].split("\\")[0]:
        raise ValueError(f"Unsafe drive-qualified path: {relative_name!r}")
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


def check_spend_limit(
    current_spend_usd: float,
    estimated_call_usd: float,
    max_cost_usd: float,
    require_approval_above_usd: float,
    approved: bool = False,
) -> None:
    """Enforce hard budget caps and human approval thresholds before paid API calls."""
    if estimated_call_usd < 0:
        raise ValueError("estimated_call_usd cannot be negative.")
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


def detect_docker_sandbox() -> dict[str, Any]:
    """Detect whether Docker CLI and daemon are available for isolated verifier execution."""
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return {
            "available": False,
            "mode": "subprocess_only",
            "warning": (
                "Docker is not installed. Python verifiers run in a restricted local subprocess "
                "(stripped secret env vars + temp dir + timeout), which is NOT a complete security sandbox."
            ),
        }
    try:
        proc = subprocess.run(
            [docker_bin, "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return {
                "available": True,
                "mode": "docker_available",
                "server_version": proc.stdout.strip(),
                "warning": "",
            }
        return {
            "available": False,
            "mode": "subprocess_only",
            "warning": (
                "Docker CLI is installed but the daemon is not running. "
                "Start Docker Desktop for container isolation; otherwise verifiers run with reduced subprocess-only protection."
            ),
        }
    except (OSError, subprocess.TimeoutExpired):
        return {
            "available": False,
            "mode": "subprocess_only",
            "warning": "Docker check timed out. Running with reduced subprocess-only protection.",
        }


def generate_session_token() -> str:
    """Create a cryptographically strong per-session CSRF token for the localhost dashboard."""
    return secrets.token_urlsafe(32)


def validate_localhost_request(
    host_header: str | None,
    origin_header: str | None,
    token_header: str | None,
    expected_token: str,
    require_token: bool = True,
) -> tuple[bool, str]:
    """Protect the localhost dashboard against DNS rebinding and cross-origin browser requests."""
    if host_header:
        host_only = host_header.split(":")[0].lower()
        if host_only not in {"127.0.0.1", "localhost", "[::1]"}:
            return False, f"Rejected non-localhost Host header: {host_header!r}"

    if origin_header:
        allowed_prefixes = (
            "http://127.0.0.1:",
            "http://localhost:",
            "http://127.0.0.1",
            "http://localhost",
        )
        if not origin_header.startswith(allowed_prefixes):
            return False, f"Rejected cross-origin request from {origin_header!r}"

    if require_token:
        if not token_header or not hmac.compare_digest(token_header, expected_token):
            return False, "Missing or invalid X-Orchestrator-Token CSRF header."

    return True, "ok"


# Backward-compatible export for v0.1.0 tests
def extract_untrusted_artifact(raw_response: str, output_format: str) -> str:
    """Legacy wrapper delegating to the v0.2.0 transport extractor."""
    from ai_orchestrator.transport import extract_artifact

    report = extract_artifact(raw_response, output_format, mode="auto")
    if not report.success or report.artifact_text is None:
        raise ValueError(report.error_message or "Could not extract artifact.")
    return report.artifact_text
