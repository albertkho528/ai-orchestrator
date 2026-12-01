# ADR-0003: Identical Task Contract for Manual Free GUIs and Automated APIs

- **Status**: Accepted
- **Date**: 2026-12-01

## Context
Starting with free web GUIs (DeepSeek, Qwen, Gemini, Kimi) minimizes upfront cash spend, but migrating later to APIs or local Ollama must not require rewriting task definitions or verifiers.

## Decision
Use a single `task.json` specification and strict artifact delimiter protocol (`<<<AI_ORCHESTRATOR_ARTIFACT_BEGIN>>>` / `<<<AI_ORCHESTRATOR_ARTIFACT_END>>>`) across both `import` (manual GUI) and `run-api` (OpenAI-compatible endpoint).
