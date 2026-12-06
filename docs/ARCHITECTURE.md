# Architecture Overview (v0.2.0)

`ai-orchestrator` uses a **single-engine, dual-interface** architecture:

- **`engine.py` (Single Source of Truth)**: Owns the 8-state machine (`awaiting_response`, `artifact_imported`, `verification_failed`, `verified`, `approved`, `escalated`, `cancelled`, `blocked`), atomic state persistence (`state.json.tmp` -> `os.replace`), lockfiles for safe concurrent CLI + Dashboard access, immutable attempts, and provenance tracking.
- **`transport.py`**: Normalizes Windows BOM/CRLF, supports Raw/File upload, Fenced, and Legacy Delimiter modes, detects Markdown corruption/truncation/multi-block ambiguity without mutating Python indentation, and computes SHA-256 hashes.
- **`verifier.py`**: Short-circuits dependent checks (`status="skipped"`) when syntax fails, and supports both restricted subprocess execution and `--sandbox docker`.
- **`cli.py` & `dashboard.py`**: Thin presentation layers calling `OrchestratorEngine` directly.
