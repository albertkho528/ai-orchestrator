# Architecture Overview

## Design Philosophy: Verification-First Thin Harness

Rather than rebuilding full LLM gateways (LiteLLM, OpenRouter) or coding agents (Aider, Codex CLI, Gemini CLI), `ai-orchestrator` implements the exact missing layer: a **deterministic verification, prompt-contract, repair, and cost-accounting harness** that treats manual free-GUI copy/paste and automated API calls identically.

```
TaskSpec (task.json)
   │
   ▼
[1. prepare] ──► Compiled Prompt (attempt_01_prompt.md)
   │
   ├──► Manual Free GUI (DeepSeek / Qwen / Gemini / Kimi) ──► [2. import]
   └──► OpenAI-Compat API (Ollama / OpenRouter / LiteLLM) ──► [2. run-api]
   │
   ▼
Untrusted Artifact (extracted via markers/fences, never auto-executed on import)
   │
   ▼
[3. verify] ──► Deterministic Verifiers (syntax, schema, regex, math/unit script)
   │
   ├── PASS ──► Human review ──► [4. approve] ──► approved/ deliverable
   └── FAIL ──► [4. repair] ──► Concise failure-only repair prompt
                   └── retries >= max_retries ──► Escalate to frontier worker
```

All state transitions are recorded in `.orchestrator_runs/<run_id>/state.json` and `.orchestrator_runs/audit_ledger.jsonl`.
