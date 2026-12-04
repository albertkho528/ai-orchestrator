# Changelog

All notable changes to `ai-orchestrator` are documented here following [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

- Track changes here until the next verified prototype milestone.

## [0.1.0] - 2026-12-01
### Added
- Zero-dependency Python 3.11+ CLI (`prepare`, `import`, `verify`, `repair`, `approve`, `run-api`, `report`).
- Compliant manual web-GUI handoff workflow with strict artifact delimiters and bounded repair prompts.
- Pluggable OpenAI-compatible API adapter with hard spend caps and human approval gates.
- Deterministic verification engine (`json_keys`, `regex_present`, `regex_absent`, `python_script`).
- Append-only JSONL audit ledger with API cost and human-time accounting.
- First real-world workload example: Intermediate Microeconomics Cobb-Douglas question generator & mathematical verifier.
- Unit and end-to-end test suite plus GitHub Actions CI workflow.
