# Changelog

All notable changes to `ai-orchestrator` are documented here following [Keep a Changelog](https://keepachangelog.com/).

<<<<<<< HEAD
## [Unreleased]

- Track changes here until the next verified prototype milestone.
=======
## [0.3.0] - 2026-12-06

### Added
- **Two-Layer Benchmark-Informed Model Recommender (`recommender.py` + `data/model_priors.json`):** Ranks free web GUIs, local Ollama, and OpenAI-compatible APIs by domain using dated, user-editable cold-start priors that automatically blend and override with verified local ledger metrics after 3+ real runs.
- **Simple / Pro Interface Modes:** Defaults to a calm 3-step Simple Mode for beginners while keeping all power controls, raw JSON editing, and keyboard shortcuts (`1`–`5`) one click away in Pro Mode.
- **GPU-Accelerated Motion & Visual 8-State Stepper:** Smooth `140ms–200ms` CSS transitions with `prefers-reduced-motion` support, animated progress rail, copy-prompt pulse feedback, staggered check reveals, and colorized unified diff viewer.
- **Automatic Human-Time Stopwatch:** Starts automatically when copying a prompt or opening a model and fills `human_minutes` on import (editable override).
- **Automated API/Ollama Loop & Live SSE (`auto_run` + `/api/events`):** Supports CLI `ai-orchestrator auto-run` and one-click dashboard Auto-Run & Escalate with real-time Server-Sent Events updates.
- **3 Universal Starter Packs:** `examples/sql_query_validation`, `examples/json_schema_extraction`, and `examples/python_unit_test_task`.
- **Cross-Platform Launchers:** Added `launch-dashboard.sh` and `launch-dashboard.command` alongside `launch-dashboard.bat`.

### Changed & Hardened
- Refactored 1,021-line `dashboard_ui.py` into clean `static/index.html`, `static/styles.css`, and `static/app.js` assets loaded via `importlib.resources` (still zero third-party runtime dependencies).
- Added strict `Content-Security-Policy` headers (`script-src 'self'`, `frame-ancestors 'none'`) and audited `app.js` for zero `innerHTML` usage.
- Hardened `--sandbox docker` with `--cap-drop=ALL` and `--security-opt=no-new-privileges`.
- Removed stray `reply1.txt` and `reply3.txt` from repository root and added `reply*.txt` to `.gitignore`.

## [0.2.0] - 2026-12-02
### Added
- Shared `OrchestratorEngine` (`src/ai_orchestrator/engine.py`) powering both CLI and local web dashboard with atomic state writes and lockfiles.
- Robust artifact transport (`src/ai_orchestrator/transport.py`) supporting raw/file/fenced/delimiter modes, UTF-8 BOM & CRLF normalization, Markdown indentation-corruption detection, truncation detection, multi-block ambiguity warnings, SHA-256 hashing, and duplicate rejection.
- Localhost web dashboard (`src/ai_orchestrator/dashboard.py` + `dashboard_ui.py`) with CSRF token + Origin validation, light/dark themes, drag-and-drop upload, extraction preview, verification center, task builder, provider catalog, and benchmark analytics.
- Windows double-click launcher (`launch-dashboard.bat`).
- CLI commands: `dashboard`, `status`, `doctor`, `inspect`, `diff`, `cancel`, `export`, plus `--json`, `--verbose`, `--run-kind`, `--import-mode`, `--sandbox`.
- Optional Docker container isolation (`--sandbox docker`) for `python_script` verifiers.
- Second domain workload example: `examples/quant_backtest_validation/` (look-ahead bias & transaction-cost verification).
- Regression tests for DeepSeek/Gemini Markdown corruption, state transitions, benchmark isolation, and live HTTP dashboard endpoints.

### Fixed
- Prevented overwriting existing attempts and verifying stale artifacts.
- Prevented escalation before verifying newly imported artifacts.
- Prevented duplicate human-time counting when identical responses are re-submitted.
- Preserved accurate `approved_author_worker` provenance separately from `origin_worker`.
- Excluded `demo` and `test` runs from real model benchmark statistics by default.
>>>>>>> 80f1232 (feat: release v0.2.0 with robust transport, 8-state engine, and local web dashboard)

## [0.1.0] - 2026-12-01
### Added
- Initial verification-first CLI harness, security basics, Cobb-Douglas microeconomics example, and 7 automated tests.
