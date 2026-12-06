# CLI Reference

Core lifecycle:
- `prepare --task <path> [--run-id <id>] [--worker <w>] [--run-kind real|demo|test|benchmark]`
- `import --run-id <id> --response-file <file|-> [--import-mode auto|raw|fenced|delimiter] [--block-index N] [--human-minutes M]`
- `verify --run-id <id> [--sandbox subprocess|docker|auto]`
- `repair --run-id <id> [--transport-only] [--worker <w>]`
- `approve --run-id <id>`
- `run-api --run-id <id> --model <m> --base-url <url> [--approve-spend]`

Operational & diagnostics:
- `dashboard [--port 8765] [--no-browser]`
- `status [--run-id <id>]`
- `inspect --run-id <id>`
- `diff --run-id <id> <attempt_a> <attempt_b>`
- `cancel --run-id <id> [--reason "..."]`
- `export --run-id <id> --dest-dir <dir>`
- `report [--hourly-rate 25] [--include-demo]`
- `doctor`
