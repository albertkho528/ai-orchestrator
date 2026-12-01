# Maintained Implementation Task List

- [x] Core data models (`TaskSpec`, `BudgetPolicy`, `RunState`, `AttemptRecord`).
- [x] Security controls (path confinement, secret redaction, spend cap & approval gate, artifact extractor).
- [x] Deterministic verifier engine (`builtin`, `json_keys`, `regex_present`, `regex_absent`, `python_script`).
- [x] Manual free-GUI CLI lifecycle (`prepare`, `import`, `verify`, `repair`, `approve`, `report`).
- [x] OpenAI-compatible stdlib API adapter (`run-api`).
- [x] First workload example (`examples/microecon_cobb_douglas/`).
- [x] Unit & end-to-end test suite (`tests/`).
- [ ] Owner: Push repository to `https://github.com/albertkho528/ai-orchestrator` and verify GitHub Actions CI.
- [ ] Owner: Run first live DeepSeek Free GUI session on `microecon_cobb_douglas` and record actual minutes/retries.
- [ ] v0.2.0: Execute 20-task A/B benchmark across workflows (see `docs/BENCHMARKING.md`).
- [ ] v0.3.0: Add optional Docker container isolation flag for `python_script` verifiers.
