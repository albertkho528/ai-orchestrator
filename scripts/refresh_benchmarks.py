"""Stdlib-only script for automated monthly benchmark catalog freshness checks & OpenRouter metadata sync."""

from __future__ import annotations

import argparse
import json
import urllib.request
from datetime import date
from pathlib import Path

PRIORS_PATH = Path(__file__).resolve().parents[1] / "src" / "ai_orchestrator" / "data" / "model_priors.json"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"


def validate_catalog(catalog: dict) -> None:
    if not isinstance(catalog.get("models"), list) or not catalog["models"]:
        raise ValueError("Catalog must contain a non-empty `models` list.")
    for m in catalog["models"]:
        for key in ("id", "label", "ratings", "cost_tier", "efficiency_prior"):
            if key not in m:
                raise ValueError(f"Model {m.get('id')} missing required field `{key}`.")


def refresh(fetch_openrouter: bool = False) -> dict:
    catalog = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    validate_catalog(catalog)

    if fetch_openrouter:
        try:
            req = urllib.request.Request(
                OPENROUTER_MODELS_URL,
                headers={"User-Agent": "ai-orchestrator-benchmark-refresh/0.4"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            live_count = len(data.get("data", []))
            catalog["openrouter_models_indexed"] = live_count
        except OSError as exc:
            print(f"[WARN] Could not reach OpenRouter public catalog: {exc}")

    catalog["as_of"] = date.today().isoformat()
    PRIORS_PATH.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    return catalog


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and refresh model_priors.json.")
    parser.add_argument("--fetch-openrouter", action="store_true", help="Fetch public OpenRouter model count metadata.")
    parser.add_argument("--check-only", action="store_true", help="Validate schema without modifying file.")
    args = parser.parse_args()

    catalog = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    validate_catalog(catalog)
    if args.check_only:
        print(f"OK: {len(catalog['models'])} models valid (as_of={catalog.get('as_of')}).")
        return 0
    updated = refresh(fetch_openrouter=args.fetch_openrouter)
    print(f"Refreshed {PRIORS_PATH} ({len(updated['models'])} models, as_of={updated['as_of']}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
