"""Deterministic verification engine for untrusted AI outputs."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from ai_orchestrator.models import CheckResult, TaskSpec, VerifierConfig


def verify_artifact(
    spec: TaskSpec,
    artifact_path: Path,
    task_base_dir: Path,
) -> list[CheckResult]:
    """Run all built-in format checks and declarative verifiers against an artifact."""
    results: list[CheckResult] = []
    text = artifact_path.read_text(encoding="utf-8")

    # 1. Built-in format sanity check
    if spec.output_format == "json":
        try:
            json.loads(text)
            results.append(CheckResult("format_json", "builtin", True, "Valid JSON document."))
        except json.JSONDecodeError as exc:
            results.append(CheckResult("format_json", "builtin", False, f"Invalid JSON: {exc}"))
    elif spec.output_format == "python_module":
        try:
            compile(text, str(artifact_path.name), "exec")
            results.append(CheckResult("format_python_syntax", "builtin", True, "Valid Python syntax."))
        except SyntaxError as exc:
            results.append(
                CheckResult("format_python_syntax", "builtin", False, f"Python SyntaxError: {exc}")
            )
    else:
        ok = bool(text.strip())
        results.append(
            CheckResult(
                "format_non_empty",
                "builtin",
                ok,
                "Non-empty markdown artifact." if ok else "Artifact is empty.",
            )
        )

    # 2. User-defined deterministic verifiers
    for verifier in spec.verifiers:
        results.append(_run_single_verifier(verifier, artifact_path, text, task_base_dir))

    return results


def _run_single_verifier(
    verifier: VerifierConfig,
    artifact_path: Path,
    text: str,
    task_base_dir: Path,
) -> CheckResult:
    if verifier.kind == "json_keys":
        required_keys = [str(k) for k in verifier.params.get("required_keys", [])]
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            return CheckResult(verifier.name, verifier.kind, False, f"JSON parse error: {exc}")
        if not isinstance(parsed, dict):
            return CheckResult(verifier.name, verifier.kind, False, "Expected top-level JSON object.")
        missing = [k for k in required_keys if k not in parsed]
        if missing:
            return CheckResult(
                verifier.name, verifier.kind, False, f"Missing required keys: {', '.join(missing)}"
            )
        return CheckResult(verifier.name, verifier.kind, True, "All required JSON keys present.")

    if verifier.kind == "regex_present":
        pattern = str(verifier.params["pattern"])
        found = re.search(pattern, text, flags=re.MULTILINE) is not None
        return CheckResult(
            verifier.name,
            verifier.kind,
            found,
            f"Matched pattern `{pattern}`." if found else f"Required pattern `{pattern}` not found.",
        )

    if verifier.kind == "regex_absent":
        pattern = str(verifier.params["pattern"])
        found = re.search(pattern, text, flags=re.MULTILINE) is not None
        return CheckResult(
            verifier.name,
            verifier.kind,
            not found,
            f"Forbidden pattern `{pattern}` detected." if found else f"No forbidden pattern `{pattern}` found.",
        )

    if verifier.kind == "python_script":
        script_rel = str(verifier.params["script"])
        timeout_sec = int(verifier.params.get("timeout_seconds", 15))
        script_path = (task_base_dir / script_rel).resolve()
        if not script_path.exists():
            return CheckResult(
                verifier.name, verifier.kind, False, f"Verifier script not found: {script_path}"
            )
        # Restricted environment: strip common API keys before executing untrusted-artifact checks.
        safe_env = {
            k: v
            for k, v in os.environ.items()
            if not any(s in k.upper() for s in ("API_KEY", "SECRET", "TOKEN", "PASSWORD"))
        }
        safe_env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, str(script_path), str(artifact_path.resolve())],
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                env=safe_env,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                f"Verifier timed out after {timeout_sec}s.",
            )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            return CheckResult(
                verifier.name, verifier.kind, True, output or "Python verifier passed."
            )
        return CheckResult(
            verifier.name,
            verifier.kind,
            False,
            output or f"Verifier exited with code {proc.returncode}.",
        )

    return CheckResult(
        verifier.name, verifier.kind, False, f"Unknown verifier kind: {verifier.kind}"
    )
