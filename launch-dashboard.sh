#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="src"
echo "Starting ai-orchestrator local web dashboard on http://127.0.0.1:8765 ..."
python3 -m ai_orchestrator dashboard --port 8765
