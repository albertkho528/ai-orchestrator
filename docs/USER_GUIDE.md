# User Guide

## Workflow A: Free Web GUI (DeepSeek, Qwen, Gemini, Kimi, Mistral Vibe)

1. **Prepare the task**:
   ```bash
   PYTHONPATH=src python3 -m ai_orchestrator prepare \
     --task examples/microecon_cobb_douglas/task.json \
     --run-id microecon-01
   ```
2. **Copy the generated prompt**: Open `.orchestrator_runs/microecon-01/attempt_01_prompt.md` and copy its full contents.
3. **Paste into your chosen free AI website** (e.g., https://chat.deepseek.com).
4. **Save the reply**: Copy the AI's complete response into a plain text file, e.g. `reply1.txt`.
5. **Import & verify**:
   ```bash
   PYTHONPATH=src python3 -m ai_orchestrator import \
     --run-id microecon-01 --response-file reply1.txt --human-minutes 2.5
   PYTHONPATH=src python3 -m ai_orchestrator verify --run-id microecon-01
   ```
6. **If verification fails**, generate a targeted repair prompt:
   ```bash
   PYTHONPATH=src python3 -m ai_orchestrator repair --run-id microecon-01
   ```
   Paste the new `attempt_02_repair_prompt.md` into the AI chat, save `reply2.txt`, and repeat `import` + `verify`. After `max_retries` failures, `repair` automatically escalates the target worker to `escalation_worker` (e.g., Gemini 4 Neon).
7. **Approve**: Once `verify` passes, inspect the artifact and promote it:
   ```bash
   PYTHONPATH=src python3 -m ai_orchestrator approve --run-id microecon-01
   ```

## Workflow B: Swapping to Local Ollama or Paid/Free APIs

Set `budget.max_cost_usd` in your `task.json` (leave `0.0` for local Ollama or `:free` models), export `AI_ORCHESTRATOR_API_KEY` if remote, and replace `import` with `run-api`:

```bash
PYTHONPATH=src python3 -m ai_orchestrator run-api \
  --run-id microecon-01 \
  --model qwen2.5-coder:14b \
  --base-url http://localhost:11434/v1
```
