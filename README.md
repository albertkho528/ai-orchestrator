# ai-orchestrator (v0.2.0)

A **verification-first, zero-dependency Python 3.11+ CLI and localhost web dashboard** for coordinating free AI web interfaces (DeepSeek, Qwen, Gemini, ChatGPT, Kimi), local Ollama models, and OpenAI-compatible APIs around deterministic verification, immutable attempt provenance, and cost-per-accepted-deliverable tracking.

Repository: https://github.com/albertkho528/ai-orchestrator

## What Is New in v0.2.0

- **Robust Artifact Transport (`transport.py`)**: Raw/file drag-and-drop import, Windows PowerShell UTF-8 BOM & CRLF handling, Markdown rendering corruption & truncation detection, multi-block disambiguation, SHA-256 hashing, and duplicate rejection without consuming retries.
- **Enforced 8-State Machine & Immutable Attempts**: Prevents overwriting attempts, verifying stale artifacts, escalating before verification, or approving unverified code. Separates transport retries from implementation retries.
- **Local Web Dashboard (`python -m ai_orchestrator dashboard`)**: Restrained, zero-emoji desktop interface bound strictly to `127.0.0.1` with per-session CSRF & Origin protection, sharing 100% of the CLI engine (`engine.py`).
- **Contamination-Free Benchmarks**: Tags runs as `real`, `benchmark`, `demo`, or `test` and excludes `demo`/`test` runs from real model metrics by default.
- **Dependent Verifier Short-Circuiting & Optional Docker Isolation**: Skips downstream Python/JSON verifiers when syntax fails, and supports `--sandbox docker` with honest reduced-protection reporting when Docker is absent.
- **Domain-Agnostic Extensibility**: Includes both Intermediate Microeconomics (`examples/microecon_cobb_douglas/`) and Quantitative Finance (`examples/quant_backtest_validation/`).

## Quickstart (Windows PowerShell)

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python -m ai_orchestrator dashboard
```

Or double-click `launch-dashboard.bat` on Windows.

## Documentation

- [Architecture & State Machine](docs/ARCHITECTURE.md)
- [Windows Setup & Troubleshooting](docs/WINDOWS_GUIDE.md)
- [Dashboard User Guide](docs/DASHBOARD_GUIDE.md)
- [CLI Reference](docs/CLI_REFERENCE.md)
- [Security Model & Honest Limitations](docs/SECURITY_MODEL.md)
- [Architecture Decision Records](docs/adr/ADR-0004-v020-transport-state-machine-and-stdlib-dashboard.md)
- [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Living Task Tracker](TASKS.md)

## License

MIT — see [LICENSE](LICENSE).
