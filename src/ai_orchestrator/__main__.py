"""CLI entry point for `python -m ai_orchestrator`."""

from __future__ import annotations

import sys

from ai_orchestrator.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
