# ai-orchestrator

A **verification-first, zero-dependency Python 3.11+ harness** for coordinating free AI web interfaces (DeepSeek, Qwen, Gemini, Kimi, Mistral Vibe), local models (Ollama), and OpenAI-compatible APIs (LiteLLM, OpenRouter, DeepSeek API) around deterministic verification and cost-per-accepted-deliverable tracking.

Repository: https://github.com/albertkho528/ai-orchestrator

## Core Principle

Instead of assuming every task requires an expensive multi-agent hierarchy, `ai-orchestrator` centers on **deterministic verification + escalation-by-failure**:

1. **Deterministic code first** wherever math, validation, or rules suffice.
2. **Free or inexpensive worker + automated verifier** (including compliant manual copy-and-paste workflows with zero website scraping).
3. **Bounded repair loop** (`max_retries`) with concise failure-only repair prompts.
4. **Escalation to a frontier model + human approval** only when cheaper tiers fail verification.

## Quickstart (Zero External Dependencies)

Requires **Python 3.11+**. No third-party packages are required to run the core CLI or tests.

```bash
# 1. Run the test suite
PYTHONPATH=src python3 -m unittest discover -s tests -v

# 2. Prepare your first task (Intermediate Microeconomics Cobb-Douglas generator)
PYTHONPATH=src python3 -m ai_orchestrator prepare \
  --task examples/microecon_cobb_douglas/task.json \
  --run-id econ-01

# 3. Test the import -> verify -> approve loop with the bundled sample worker output
PYTHONPATH=src python3 -m ai_orchestrator import \
  --run-id econ-01 \
  --response-file examples/microecon_cobb_douglas/sample_worker_output.txt \
  --human-minutes 2.0

PYTHONPATH=src python3 -m ai_orchestrator verify --run-id econ-01
PYTHONPATH=src python3 -m ai_orchestrator approve --run-id econ-01
PYTHONPATH=src python3 -m ai_orchestrator report
```

*(On Windows PowerShell, set `$env:PYTHONPATH="src"` before running `python -m ai_orchestrator ...`, or install locally with `pip install --no-build-isolation -e .`.)*

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Installation Guide](docs/INSTALLATION.md)
- [User Guide (Free GUI + API Workflows)](docs/USER_GUIDE.md)
- [Owner Handoff & GitHub Bootstrap Steps](docs/OWNER_HANDOFF.md)
- [Model Evaluation Methodology](docs/MODEL_EVALUATION.md)
- [Benchmarking Protocol](docs/BENCHMARKING.md)
- [Security Model](docs/SECURITY_MODEL.md)
- [Testing Guide](docs/TESTING.md)
- [Architecture Decision Records](docs/adr/ADR-0001-thin-verification-first-harness.md)
- [Roadmap](ROADMAP.md) & [Maintained Task List](TASKS.md)

## Known Limitations (v0.1.0 MVP)

- No web dashboard (intentionally omitted until core workflow benchmarks justify one).
- Python verifier scripts run in a subprocess with stripped secret environment variables and a hard timeout, not a full OS container/VM sandbox — always review untrusted code before executing outside a container.
- Automated API calls require setting `budget.max_cost_usd > 0` in `task.json` and passing `--approve-spend` above the configured threshold.

## License

MIT — see [LICENSE](LICENSE).
