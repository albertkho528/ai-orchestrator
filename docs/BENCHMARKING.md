# Benchmarking Protocol

To prove whether multi-model delegation saves total cost without sacrificing quality, run a controlled 20-task suite (10 coding/question-generator tasks + 10 analytical/conceptual microeconomics tasks) across 6 arms:
1. Single frontier model alone (Gemini 4 Neon or ChatGPT Plus).
2. Cheap/free model alone with simple prompt.
3. Cheap/free model with expert-written `task.json` spec.
4. Cheap/free model + deterministic verification & repair loop (up to 2 retries).
5. Bottom-up escalation (free worker -> frontier escalation on failure).
6. Off-the-shelf coding agent baseline (Aider Architect/Editor or Gemini CLI).

Run `PYTHONPATH=src python3 -m ai_orchestrator report --hourly-rate 25` after each arm to compare acceptance rate, retry count, API spend, human minutes, and effective cost per approved deliverable.
