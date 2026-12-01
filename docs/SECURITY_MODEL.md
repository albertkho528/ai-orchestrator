# Security Model

1. **Untrusted Model Output**: Imported responses are stored as inert text and extracted via delimiters/fences; nothing is executed during `import`.
2. **Path Confinement**: `safe_resolve_under()` blocks absolute paths and `..` traversal.
3. **Secret Redaction**: Prompts and JSONL audit logs pass through `redact_secrets()`. Subprocess verifiers strip `API_KEY`, `SECRET`, `TOKEN`, and `PASSWORD` environment variables.
4. **Spend & Action Guardrails**: `BudgetPolicy` enforces `max_cost_usd` hard caps and requires explicit `--approve-spend` above `require_approval_above_usd`.
5. **Human Approval Gate**: `approve` refuses unverified artifacts; destructive operations and production deployments remain strictly human-triggered.
6. **ToS Compliance**: No browser automation, scraping, or rate-limit evasion is implemented or permitted.
