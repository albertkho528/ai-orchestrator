# AGENTS.md — Instructions for AI Coding Agents

1. Keep business logic exclusively inside `src/ai_orchestrator/engine.py` — never duplicate workflow logic between `cli.py` and `dashboard.py`.
2. Preserve Python 3.11–3.14+ compatibility and zero required runtime dependencies unless an ADR approves a dependency.
3. Never silently mutate Python indentation during artifact extraction.
4. Keep the local dashboard bound to `127.0.0.1` with CSRF + Origin validation intact.
5. Run `PYTHONPATH=src python -m unittest discover -s tests -v` before claiming completion.
