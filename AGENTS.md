# AGENTS.md — Instructions for AI Coding Agents

When working in this repository:
1. **Preserve zero runtime dependencies** in `src/ai_orchestrator/` unless an ADR explicitly approves a dependency.
2. **Never bypass security controls**: keep path traversal checks (`safe_resolve_under`), secret redaction, spend caps, and untrusted-output extraction intact.
3. **Never automate or scrape consumer web GUIs** (DeepSeek, Gemini, ChatGPT, Qwen, Kimi, Mistral). Free GUI support must remain strictly user-driven copy/paste or file import.
4. **Verify before claiming success**: run `PYTHONPATH=src python3 -m unittest discover -s tests -v` and confirm exit code 0.
5. **Keep domain workloads separate**: example tasks belong under `examples/`, never hard-coded inside `src/ai_orchestrator/`.
