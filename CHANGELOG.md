# Changelog

All notable changes to `ai-orchestrator` are documented here following [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

- Track changes here until the next verified prototype milestone.
## [0.4.2] - 2026-12-06

### Fixed
- Repaired the dashboard's Quick Task title parsing so its JavaScript loads again.
- Added regression checks for frontend JavaScript syntax (when Node.js is available) and JavaScript references to HTML element IDs.

## [0.4.1] - 2026-12-06

### Added
- Added the one-box Quick Task Creator and the Maximize Output routing option.
- Simplified the dashboard task cards.

## [0.4.0] - 2026-12-06

### Added
- **Built-In `ai-orchestrator` Benchmark Suite & 4-Quadrant Matrix (`bench` CLI + `/api/benchmark-suite` + interactive SVG scatter plot):** Classifies models into 4 quadrants (**Best Quadrant / Champions**, **Heavy Hitters / Escalation**, **Fast Drafts**, **Low ROI**). Auto-Pick always selects from the Best Quadrant first, seamlessly upgrading from dated priors to your own verified runs.
- **16-Model Specific Multi-Tier Catalog (`model_priors.json` & `DEFAULT_PROVIDERS`):** Exact model identities (`DeepSeek-R1`, `DeepSeek-V3`, `Google Gemini 2.5 Pro`, `Gemini 2.5 Flash`, `Anthropic Claude 3.7 Sonnet`, `Claude 3.5 Haiku`, `OpenAI o3`, `o4-mini`, `GPT-4o`, `Qwen 2.5 Coder 32B`, `Mistral Codestral`, `Kimi Web Auto-Routed`, `Ollama Qwen2.5-Coder 14B/7B`) with cost-tier filter pills, brand monograms, and exact Web Picker Hints.
- **Beginner Onboarding System:** 4-step interactive tutorial modal on first launch (replayable anytime), **30-Second Interactive Demo** button (`/api/demo`), and contextual `?` info tooltips across every workflow concept.
- **Perfectionist Visual Polish:** Crisp 1.5px-stroke inline SVG icon library, copy-to-checkmark morph animation, minimalist empty-state SVG art, elevated dark/light surface tokens, and Green AI `escalations_avoided_rate` KPI.
- **Sustainability Automation:** Monthly GitHub Actions workflow (`.github/workflows/benchmark-refresh.yml`) + `scripts/refresh_benchmarks.py` and in-app 45-day prior freshness guard.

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

## [0.1.0] - 2026-12-01
### Added
- Initial verification-first CLI harness, security basics, Cobb-Douglas microeconomics example, and 7 automated tests.
