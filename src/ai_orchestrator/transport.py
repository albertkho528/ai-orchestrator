"""Robust artifact transport protocol: BOM/CRLF normalization, multi-mode extraction, corruption & truncation detection."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from ai_orchestrator.security import BEGIN_MARKER, END_MARKER

SMART_QUOTE_CHARS = ("\u2018", "\u2019", "\u201c", "\u201d")
INVISIBLE_CORRUPTION_CHARS = ("\u00a0", "\u200b", "\u200c", "\u200d", "\ufeff")

TRUNCATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"#\s*(?:rest of|remaining)\s+code\s+(?:unchanged|omitted)", re.IGNORECASE),
    re.compile(r"#\s*\.\.\.\s*(?:omitted|truncated|existing code)", re.IGNORECASE),
)


@dataclass
class ExtractionReport:
    """Structured result of extracting an untrusted artifact without executing it."""

    success: bool
    mode_used: str
    artifact_text: str | None = None
    artifact_sha256: str | None = None
    warnings: list[str] = field(default_factory=list)
    corruption_suspected: bool = False
    truncated: bool = False
    ambiguous_blocks: bool = False
    block_count: int = 0
    candidate_blocks: list[dict[str, Any]] = field(default_factory=list)
    bom_stripped: bool = False
    crlf_normalized: bool = False
    failure_category: str = ""  # "" | "extraction_failed" | "markdown_corruption" | "ambiguous_blocks" | "truncated"
    error_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_text(raw: str) -> tuple[str, bool, bool]:
    """Strip UTF-8 BOM (common in Windows PowerShell) and normalize line endings to LF."""
    bom_stripped = raw.startswith("\ufeff")
    if bom_stripped:
        raw = raw.lstrip("\ufeff")
    crlf_normalized = "\r\n" in raw or "\r" in raw
    if crlf_normalized:
        raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    return raw, bom_stripped, crlf_normalized


def _strip_single_fence(text: str) -> str:
    match = re.fullmatch(r"```(?:[a-zA-Z0-9_+-]+)?[ \t]*\n(.*?)```", text.strip(), flags=re.DOTALL)
    return match.group(1).rstrip("\n") if match else text


def _find_fenced_blocks(text: str) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for idx, match in enumerate(
        re.finditer(r"```([a-zA-Z0-9_+-]*)[ \t]*\n(.*?)```", text, flags=re.DOTALL)
    ):
        lang = match.group(1).strip().lower()
        body = match.group(2).rstrip("\n")
        first_line = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        blocks.append(
            {
                "index": idx,
                "language": lang or "plain",
                "line_count": len(body.splitlines()),
                "char_count": len(body),
                "preview": first_line[:90],
                "content": body,
            }
        )
    return blocks


def _inspect_python_corruption(code: str) -> list[str]:
    """Detect consumer web-GUI Markdown/clipboard corruption without mutating indentation."""
    warnings: list[str] = []

    if any(ch in code for ch in SMART_QUOTE_CHARS):
        warnings.append(
            "Smart/curly quotation marks detected (likely copied from rendered rich text instead of Copy Code)."
        )
    if any(ch in code for ch in ("\u00a0", "\u200b", "\u200c", "\u200d")):
        warnings.append(
            "Non-breaking or zero-width Unicode spaces detected (clipboard formatting corruption)."
        )

    # Detect flattened indentation right after block headers (e.g. DeepSeek/Gemini rendered paste)
    lines = code.splitlines()
    for i, line in enumerate(lines[:-1]):
        stripped = line.strip()
        if re.match(r"^(?:async\s+)?(?:def|class)\s+[A-Za-z_][A-Za-z0-9_]*.*:\s*$", stripped):
            # Look ahead to first non-empty line
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                header_indent = len(line) - len(line.lstrip(" \t"))
                next_indent = len(lines[j]) - len(lines[j].lstrip(" \t"))
                if next_indent <= header_indent:
                    warnings.append(
                        f"Line {j + 1}: unindented body immediately after `{stripped[:50]}` — "
                        "likely flattened indentation from copying rendered web chat text."
                    )
                    break

    # Detect Markdown bold/heading artifacts pasted into Python
    if re.search(r"^\s*\*\*[^*]+\*\*\s*$", code, flags=re.MULTILINE):
        warnings.append("Markdown bold heading line (`**...**`) found inside Python source.")

    return warnings


def _detect_truncation(raw_text: str, extracted: str) -> list[str]:
    warnings: list[str] = []
    fence_count = len(re.findall(r"(?m)^```", raw_text))
    if fence_count % 2 == 1:
        warnings.append("Unclosed Markdown code fence (```) detected — response may be truncated.")
    for pat in TRUNCATION_PATTERNS:
        if pat.search(extracted):
            warnings.append("Placeholder omission comment detected (e.g. '# rest of code unchanged').")
            break
    return warnings


def extract_artifact(
    raw_response: str,
    output_format: str,
    mode: str = "auto",
    block_index: int | None = None,
) -> ExtractionReport:
    """Extract an artifact safely, preserving exact whitespace/indentation and diagnosing corruption.

    Modes:
    - "raw": Treat entire input (after BOM/CRLF normalization) as the literal artifact.
             Recommended for direct file upload or clicking the AI site's "Copy code" button.
    - "delimiter": Require explicit BEGIN_MARKER / END_MARKER delimiters.
    - "fenced": Extract from Markdown fenced code blocks.
    - "auto": Delimiters -> fenced blocks -> raw fallback (with corruption/ambiguity checks).
    """
    normalized, bom_stripped, crlf_normalized = normalize_text(raw_response)
    warnings: list[str] = []
    if bom_stripped:
        warnings.append("UTF-8 BOM stripped (common with Windows PowerShell file redirects).")
    if crlf_normalized:
        warnings.append("Windows CRLF line endings normalized to LF.")

    if not normalized.strip():
        return ExtractionReport(
            success=False,
            mode_used=mode,
            warnings=warnings,
            bom_stripped=bom_stripped,
            crlf_normalized=crlf_normalized,
            failure_category="extraction_failed",
            error_message="Imported response is empty.",
        )

    extracted: str | None = None
    mode_used = mode
    candidate_blocks: list[dict[str, Any]] = []
    ambiguous_blocks = False

    if mode == "raw":
        extracted = normalized.rstrip("\n")
        mode_used = "raw"
    elif mode in {"delimiter", "auto"} and BEGIN_MARKER in normalized and END_MARKER in normalized:
        start = normalized.index(BEGIN_MARKER) + len(BEGIN_MARKER)
        end = normalized.index(END_MARKER, start)
        payload = normalized[start:end].strip("\n")
        extracted = _strip_single_fence(payload)
        mode_used = "delimiter"
    elif mode == "delimiter":
        return ExtractionReport(
            success=False,
            mode_used="delimiter",
            warnings=warnings,
            bom_stripped=bom_stripped,
            crlf_normalized=crlf_normalized,
            failure_category="extraction_failed",
            error_message=f"Required delimiters {BEGIN_MARKER} ... {END_MARKER} not found.",
        )

    if extracted is None and mode in {"fenced", "auto"}:
        blocks = _find_fenced_blocks(normalized)
        candidate_blocks = [
            {k: v for k, v in b.items() if k != "content"} for b in blocks
        ]
        if blocks:
            preferred = blocks
            if output_format == "python_module":
                py_blocks = [b for b in blocks if b["language"] in {"python", "py"}]
                if py_blocks:
                    preferred = py_blocks
            elif output_format == "json":
                js_blocks = [b for b in blocks if b["language"] == "json"]
                if js_blocks:
                    preferred = js_blocks

            if block_index is not None:
                if 0 <= block_index < len(blocks):
                    extracted = blocks[block_index]["content"]
                    mode_used = f"fenced[{block_index}]"
                else:
                    return ExtractionReport(
                        success=False,
                        mode_used="fenced",
                        warnings=warnings,
                        block_count=len(blocks),
                        candidate_blocks=candidate_blocks,
                        bom_stripped=bom_stripped,
                        crlf_normalized=crlf_normalized,
                        failure_category="extraction_failed",
                        error_message=f"Invalid block_index {block_index}; found {len(blocks)} blocks.",
                    )
            else:
                if len(preferred) > 1:
                    # Check if secondary blocks are non-trivial (> 5 lines)
                    substantial = [b for b in preferred if b["line_count"] >= 5]
                    if len(substantial) > 1:
                        ambiguous_blocks = True
                        warnings.append(
                            f"Detected {len(substantial)} substantial code blocks; selected the longest block. "
                            "Specify --block-index (or pick a block in the dashboard) if the wrong block was chosen."
                        )
                chosen = max(preferred, key=lambda b: b["char_count"])
                extracted = chosen["content"]
                mode_used = f"fenced[{chosen['index']}]"

    if extracted is None and mode == "auto":
        stripped = normalized.strip()
        if output_format == "markdown":
            extracted = stripped
            mode_used = "raw_markdown"
        elif output_format == "json" and (stripped.startswith("{") or stripped.startswith("[")):
            extracted = stripped
            mode_used = "raw_json"
        elif output_format == "python_module" and (
            re.search(r"(?m)^(?:from\s+\S+\s+import|import\s+\S+|def\s+\w+|class\s+\w+)", stripped)
        ):
            # Allow raw Python pasted via "Copy code" button even in auto mode!
            extracted = normalized.rstrip("\n")
            mode_used = "raw_python_fallback"
            warnings.append(
                "No delimiters or code fences found; imported as raw Python source. "
                "Prefer Raw/File upload mode when copying directly from a code block."
            )

    if extracted is None:
        return ExtractionReport(
            success=False,
            mode_used=mode,
            warnings=warnings,
            block_count=len(candidate_blocks),
            candidate_blocks=candidate_blocks,
            bom_stripped=bom_stripped,
            crlf_normalized=crlf_normalized,
            failure_category="extraction_failed",
            error_message=(
                "Could not extract artifact. Upload the source file directly, use --import-mode raw "
                "after clicking 'Copy code', or wrap output in a single fenced code block."
            ),
        )

    trunc_warnings = _detect_truncation(normalized, extracted)
    warnings.extend(trunc_warnings)
    truncated = bool(trunc_warnings)

    corruption_warnings: list[str] = []
    if output_format == "python_module":
        corruption_warnings = _inspect_python_corruption(extracted)
        warnings.extend(corruption_warnings)

    corruption_suspected = bool(corruption_warnings)
    failure_category = ""
    if corruption_suspected:
        failure_category = "markdown_corruption"
    elif truncated:
        failure_category = "truncated"
    elif ambiguous_blocks:
        failure_category = "ambiguous_blocks"

    return ExtractionReport(
        success=True,
        mode_used=mode_used,
        artifact_text=extracted,
        artifact_sha256=compute_sha256(extracted),
        warnings=warnings,
        corruption_suspected=corruption_suspected,
        truncated=truncated,
        ambiguous_blocks=ambiguous_blocks,
        block_count=len(candidate_blocks),
        candidate_blocks=candidate_blocks,
        bom_stripped=bom_stripped,
        crlf_normalized=crlf_normalized,
        failure_category=failure_category,
    )
