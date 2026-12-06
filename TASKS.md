# Living Task Tracker

## Completed and Verified
- Robust artifact transport (`transport.py`) with BOM/CRLF, raw/file/fenced/delimiter modes, corruption & truncation detection, and duplicate hashing.
- Enforced 8-state machine with immutable attempts, accurate `approved_author_worker` provenance, and `run_kind` benchmark isolation.
- Localhost web dashboard (`dashboard.py` + `dashboard_ui.py`) sharing `OrchestratorEngine` with CSRF/Origin protection.
- Dependent verifier short-circuiting (`skipped` status) and optional Docker isolation command path.
- Second workload example (`examples/quant_backtest_validation/`).
- Automated test suite covering transport regressions, state transitions, security, and live HTTP dashboard API.

## Implemented but Unverified (Requires Owner Environment)
- `launch-dashboard.bat` on Windows 11 PowerShell with Python 3.14.3.
- `--sandbox docker` execution against a live Docker Desktop daemon.
- GitHub Actions CI matrix on `windows-latest` + Python 3.14.

## Planned
- Multi-file unified diff / ZIP bundle transport for multi-module coding tasks (v0.3.0).
- 20-task empirical A/B benchmark comparing Free GUI vs. DeepSeek API vs. Gemini 4 Neon.

## Rejected with Justification
- **14-state workflow machine**: Reduced to 8 states to avoid dead transitions while enforcing every integrity invariant.
- **Base64 / JSON-escaped default transport**: Rejected as default because LLMs introduce encoding errors and 33% token overhead; replaced by raw file upload / Copy-Code raw paste + strict single-fence extraction.
- **FastAPI / React / Node.js stack**: Rejected for v0.2.0 because compiled C-extensions frequently break on Python 3.14 Windows setups; stdlib `ThreadingHTTPServer` + vanilla JS installs in 0 seconds with zero dependencies.
