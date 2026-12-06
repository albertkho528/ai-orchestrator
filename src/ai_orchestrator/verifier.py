"""Deterministic verification engine with dependent-check short-circuiting and optional Docker isolation."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ai_orchestrator.models import CheckResult, TaskSpec, VerifierConfig
from ai_orchestrator.security import detect_docker_sandbox


def verify_artifact(
    spec: TaskSpec,
    artifact_path: Path,
    task_base_dir: Path,
    sandbox_mode: str = "subprocess",
) -> list[CheckResult]:
    """Run prerequisite format checks, then declarative verifiers (skipping dependents on syntax failure)."""
    results: list[CheckResult] = []
    text = artifact_path.read_text(encoding="utf-8")
    syntax_ok = True

    # 1. Prerequisite built-in format check
    if spec.output_format == "json":
        try:
            json.loads(text)
            results.append(
                CheckResult(
                    name="format_json",
                    kind="builtin",
                    passed=True,
                    status="passed",
                    category="syntax",
                    message="Valid JSON document.",
                )
            )
        except json.JSONDecodeError as exc:
            syntax_ok = False
            results.append(
                CheckResult(
                    name="format_json",
                    kind="builtin",
                    passed=False,
                    status="failed",
                    category="syntax",
                    file_line=f"{artifact_path.name}:{exc.lineno}",
                    message=f"Invalid JSON at line {exc.lineno}, col {exc.colno}: {exc.msg}",
                    raw_output=str(exc),
                    recommended_action="Re-import raw JSON or run repair to fix syntax.",
                )
            )
    elif spec.output_format == "python_module":
        try:
            compile(text, str(artifact_path.name), "exec")
            results.append(
                CheckResult(
                    name="format_python_syntax",
                    kind="builtin",
                    passed=True,
                    status="passed",
                    category="syntax",
                    message="Valid Python syntax.",
                )
            )
        except IndentationError as exc:
            syntax_ok = False
            results.append(
                CheckResult(
                    name="format_python_syntax",
                    kind="builtin",
                    passed=False,
                    status="failed",
                    category="markdown_corruption_or_syntax",
                    file_line=f"{artifact_path.name}:{exc.lineno or '?'}",
                    message=f"IndentationError at line {exc.lineno}: {exc.msg}",
                    raw_output=f"{exc.text or ''}".rstrip(),
                    recommended_action=(
                        "Likely web-UI Markdown/clipboard indentation flattening. Use the AI site's "
                        "'Copy code' button or upload the file directly via Raw mode before consuming a model retry."
                    ),
                )
            )
        except SyntaxError as exc:
            syntax_ok = False
            results.append(
                CheckResult(
                    name="format_python_syntax",
                    kind="builtin",
                    passed=False,
                    status="failed",
                    category="syntax",
                    file_line=f"{artifact_path.name}:{exc.lineno or '?'}",
                    message=f"SyntaxError at line {exc.lineno}: {exc.msg}",
                    raw_output=f"{exc.text or ''}".rstrip(),
                    recommended_action="Inspect the line above; run repair if model-generated, or re-import cleanly if truncated.",
                )
            )
    else:
        ok = bool(text.strip())
        syntax_ok = ok
        results.append(
            CheckResult(
                name="format_non_empty",
                kind="builtin",
                passed=ok,
                status="passed" if ok else "failed",
                category="syntax",
                message="Non-empty markdown artifact." if ok else "Artifact is empty.",
                recommended_action="" if ok else "Import a non-empty markdown response.",
            )
        )

    # 2. Declarative verifiers with prerequisite short-circuiting
    for verifier in spec.verifiers:
        if not syntax_ok and verifier.kind in {"python_script", "json_keys"}:
            results.append(
                CheckResult(
                    name=verifier.name,
                    kind=verifier.kind,
                    passed=False,
                    status="skipped",
                    category="prerequisite_failed",
                    message="Skipped because prerequisite syntax validation failed.",
                    recommended_action="Fix the syntax/indentation error first, then re-verify.",
                )
            )
            continue
        results.append(_run_single_verifier(verifier, artifact_path, text, task_base_dir, sandbox_mode))

    return results


def _run_single_verifier(
    verifier: VerifierConfig,
    artifact_path: Path,
    text: str,
    task_base_dir: Path,
    sandbox_mode: str,
) -> CheckResult:
    if verifier.kind == "json_keys":
        required_keys = [str(k) for k in verifier.params.get("required_keys", [])]
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                f"JSON parse error: {exc}",
                status="failed",
                category="schema",
                recommended_action="Repair JSON syntax.",
            )
        if not isinstance(parsed, dict):
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                "Expected top-level JSON object.",
                status="failed",
                category="schema",
                recommended_action="Return a JSON object containing the required keys.",
            )
        missing = [k for k in required_keys if k not in parsed]
        if missing:
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                f"Missing required keys: {', '.join(missing)}",
                status="failed",
                category="schema",
                recommended_action=f"Add missing keys: {', '.join(missing)}.",
            )
        return CheckResult(
            verifier.name, verifier.kind, True, "All required JSON keys present.", status="passed", category="schema"
        )

    if verifier.kind == "regex_present":
        pattern = str(verifier.params["pattern"])
        found = re.search(pattern, text, flags=re.MULTILINE) is not None
        return CheckResult(
            verifier.name,
            verifier.kind,
            found,
            f"Matched pattern `{pattern}`." if found else f"Required pattern `{pattern}` not found.",
            status="passed" if found else "failed",
            category="pattern",
            recommended_action="" if found else f"Ensure output satisfies pattern `{pattern}`.",
        )

    if verifier.kind == "regex_absent":
        pattern = str(verifier.params["pattern"])
        match = re.search(pattern, text, flags=re.MULTILINE)
        found = match is not None
        line_no = text[: match.start()].count("\n") + 1 if match else ""
        return CheckResult(
            verifier.name,
            verifier.kind,
            not found,
            f"Forbidden pattern `{pattern}` detected." if found else f"No forbidden pattern `{pattern}` found.",
            status="failed" if found else "passed",
            category="security",
            file_line=f"{artifact_path.name}:{line_no}" if line_no else "",
            recommended_action="Remove forbidden call/import before executing." if found else "",
        )

    if verifier.kind == "python_script":
        return _run_python_script_verifier(verifier, artifact_path, task_base_dir, sandbox_mode)

    return CheckResult(
        verifier.name,
        verifier.kind,
        False,
        f"Unknown verifier kind: {verifier.kind}",
        status="failed",
        category="config",
        recommended_action="Check task.json verifier configuration.",
    )


def _run_python_script_verifier(
    verifier: VerifierConfig,
    artifact_path: Path,
    task_base_dir: Path,
    sandbox_mode: str,
) -> CheckResult:
    script_rel = str(verifier.params["script"])
    timeout_sec = int(verifier.params.get("timeout_seconds", 15))
    script_path = (task_base_dir / script_rel).resolve()
    if not script_path.exists():
        return CheckResult(
            verifier.name,
            verifier.kind,
            False,
            f"Verifier script not found: {script_path}",
            status="failed",
            category="config",
            recommended_action="Verify the script path in task.json.",
        )

    with tempfile.TemporaryDirectory(prefix="ai_orch_verify_") as tmp_dir:
        tmp = Path(tmp_dir)
        staged_script = tmp / script_path.name
        staged_artifact = tmp / artifact_path.name
        shutil.copy2(script_path, staged_script)
        shutil.copy2(artifact_path, staged_artifact)

        use_docker = sandbox_mode == "docker"
        if sandbox_mode == "auto":
            use_docker = bool(detect_docker_sandbox().get("available"))

        if use_docker:
            cmd = [
                "docker",
                "run",
                "--rm",
                "--network=none",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--memory=256m",
                "--cpus=1",
                "--pids-limit=64",
                "--user=65534:65534",
                "-v",
                f"{tmp.resolve()}:/work:ro",
                "-w",
                "/work",
                "python:3.11-slim",
                "python",
                "-I",
                f"/work/{staged_script.name}",
                f"/work/{staged_artifact.name}",
            ]
            env = None
            cwd = None
        else:
            safe_env = {
                k: v
                for k, v in os.environ.items()
                if not any(s in k.upper() for s in ("API_KEY", "SECRET", "TOKEN", "PASSWORD"))
            }
            safe_env["PYTHONDONTWRITEBYTECODE"] = "1"
            cmd = [sys.executable, "-I", str(staged_script), str(staged_artifact)]
            env = safe_env
            cwd = str(tmp)

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                env=env,
                cwd=cwd,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                f"Verifier timed out after {timeout_sec}s.",
                status="failed",
                category="timeout",
                recommended_action="Check for infinite loops or slow computations in the generated code.",
            )
        except OSError as exc:
            return CheckResult(
                verifier.name,
                verifier.kind,
                False,
                f"Failed to execute verifier: {exc}",
                status="failed",
                category="runtime",
                recommended_action="Inspect local Python or Docker installation via `ai-orchestrator doctor`.",
            )

    raw_output = (proc.stdout + "\n" + proc.stderr).strip()
    summary = raw_output.splitlines()[-1] if raw_output else ""
    if proc.returncode == 0:
        return CheckResult(
            verifier.name,
            verifier.kind,
            True,
            summary or "Python verifier passed.",
            status="passed",
            category="domain_verification",
            raw_output=raw_output,
        )
    return CheckResult(
        verifier.name,
        verifier.kind,
        False,
        summary or f"Verifier exited with code {proc.returncode}.",
        status="failed",
        category="domain_verification",
        raw_output=raw_output,
        recommended_action="Run `repair` to send this exact verification failure back to the worker.",
    )
