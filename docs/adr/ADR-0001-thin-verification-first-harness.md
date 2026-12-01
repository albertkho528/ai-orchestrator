# ADR-0001: Verification-First Thin Harness Over Custom Multi-Agent Platform

- **Status**: Accepted
- **Date**: 2026-12-01

## Context
Existing open-source tools (LiteLLM, OpenRouter, LangGraph, Aider, Codex CLI, Gemini CLI) already solve API routing and autonomous coding. None cleanly support a compliant, verifiable free web-GUI copy/paste workflow with human-time and cost-per-accepted-deliverable tracking.

## Decision
Build a thin, verification-first harness that owns declarative task specs, manual/API worker parity, deterministic verification, bounded repair loops, and audit logging. Delegate automated multi-provider routing to LiteLLM/OpenRouter only when benchmarks justify paid API automation.
