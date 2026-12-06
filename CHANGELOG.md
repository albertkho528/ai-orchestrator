# Changelog

All notable changes to `ai-orchestrator` are documented here following [Keep a Changelog](https://keepachangelog.com/).

<<<<<<< HEAD
## [Unreleased]

- Track changes here until the next verified prototype milestone.
=======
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
