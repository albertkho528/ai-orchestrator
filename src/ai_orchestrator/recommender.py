"""Two-layer benchmark-informed model recommender (dated public priors + verified local ledger override)."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

from ai_orchestrator.ledger import summarize_runs

MIN_LOCAL_RUNS_FOR_OVERRIDE = 3

DOMAIN_TO_BUCKET: dict[str, str] = {
    "coding": "coding",
    "software": "coding",
    "python": "coding",
    "sql": "coding",
    "database": "coding",
    "microeconomics": "quant_math",
    "quant_finance": "quant_math",
    "quant": "quant_math",
    "finance": "quant_math",
    "math": "quant_math",
    "economics": "quant_math",
    "json": "structured_json",
    "extraction": "structured_json",
    "data": "structured_json",
    "schema": "structured_json",
    "general": "writing_general",
    "writing": "writing_general",
    "research": "writing_general",
    "markdown": "writing_general",
}

FREE_COST_TIERS = frozenset({"free_web", "local_free", "subscription"})


def map_domain_to_bucket(domain: str) -> str:
    key = (domain or "general").strip().lower().replace("-", "_").replace(" ", "_")
    if key in DOMAIN_TO_BUCKET:
        return DOMAIN_TO_BUCKET[key]
    for token, bucket in DOMAIN_TO_BUCKET.items():
        if token in key:
            return bucket
    return "writing_general"


def load_default_priors() -> dict[str, Any]:
    data_file = resources.files("ai_orchestrator.data").joinpath("model_priors.json")
    return json.loads(data_file.read_text(encoding="utf-8"))


def load_priors(runs_dir: Path) -> dict[str, Any]:
    override_path = runs_dir / "model_priors.json"
    if override_path.exists():
        try:
            loaded = json.loads(override_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("models"), list):
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return load_default_priors()


def save_priors(runs_dir: Path, catalog: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(catalog, dict) or not isinstance(catalog.get("models"), list):
        raise ValueError("Benchmark priors catalog must be a JSON object containing a `models` list.")
    for entry in catalog["models"]:
        if not isinstance(entry, dict) or not entry.get("id") or not isinstance(entry.get("ratings"), dict):
            raise ValueError("Each model entry in `models` must include `id` and `ratings`.")
    runs_dir.mkdir(parents=True, exist_ok=True)
    out_path = runs_dir / "model_priors.json"
    out_path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    return catalog


def _compute_local_score(worker_stat: dict[str, Any]) -> float:
    runs = max(1, int(worker_stat.get("runs", 0)))
    acceptance = float(worker_stat.get("acceptance_rate", 0.0))
    first_pass = float(worker_stat.get("first_pass_rate", 0.0))
    transport_fails = int(worker_stat.get("transport_failures", 0))
    impl_fails = int(worker_stat.get("impl_failures", 0))
    reliability_penalty = min(20.0, (transport_fails * 4.0 + impl_fails * 6.0) / runs)
    raw = (first_pass * 55.0) + (acceptance * 45.0) - reliability_penalty
    return round(max(0.0, min(100.0, raw)), 1)


def recommend_models(
    runs_dir: Path,
    domain: str = "general",
    max_cost_usd: float = 0.0,
    hourly_rate: float = 25.0,
    include_kinds: tuple[str, ...] = ("real", "benchmark"),
    prefer_automated: bool = False,
    top_k: int = 8,
) -> dict[str, Any]:
    """Rank models using dated cold-start priors blended with verified local ledger performance."""
    catalog = load_priors(runs_dir)
    as_of = str(catalog.get("as_of", "unknown"))
    bucket = map_domain_to_bucket(domain)
    report = summarize_runs(runs_dir, human_hourly_rate_usd=hourly_rate, include_kinds=include_kinds)
    local_by_worker = {row["worker"]: row for row in report.get("by_worker", [])}

    ranked: list[dict[str, Any]] = []
    for model in catalog.get("models", []):
        model_id = str(model["id"])
        ratings = model.get("ratings", {})
        prior_score = float(ratings.get(bucket, ratings.get("writing_general", 75.0)))
        cost_tier = str(model.get("cost_tier", "free_web"))
        mode = str(model.get("mode", "manual"))
        requires_budget = max_cost_usd <= 0.0 and cost_tier not in FREE_COST_TIERS

        local_stat = local_by_worker.get(model_id)
        local_runs = int(local_stat["runs"]) if local_stat else 0
        local_score: float | None = None
        if local_stat and local_runs > 0:
            local_score = _compute_local_score(local_stat)

        if local_score is not None and local_runs >= MIN_LOCAL_RUNS_FOR_OVERRIDE:
            local_weight = min(0.85, local_runs / (local_runs + 2.0))
            blended = (local_score * local_weight) + (prior_score * (1.0 - local_weight))
            source_badge = f"Verified Local Rating ({local_runs} runs)"
            rating_source = "local_verified"
        elif local_score is not None and local_runs > 0:
            local_weight = 0.25 * (local_runs / MIN_LOCAL_RUNS_FOR_OVERRIDE)
            blended = (local_score * local_weight) + (prior_score * (1.0 - local_weight))
            source_badge = f"Prior + {local_runs} Local Run{'s' if local_runs != 1 else ''}"
            rating_source = "blended_early"
        else:
            blended = prior_score
            source_badge = f"Public Prior (as of {as_of})"
            rating_source = "public_prior"

        # Apply practical routing adjustments without falsifying raw capability scores
        rank_score = blended
        if requires_budget:
            rank_score -= 18.0
        if prefer_automated and mode == "automated":
            rank_score += 6.0
        elif not prefer_automated and mode == "automated" and not requires_budget:
            rank_score += 2.0  # Slight bonus for avoiding clipboard corruption

        # Build concise plain-English explanation
        if rating_source == "local_verified" and local_stat:
            pct = round(float(local_stat["acceptance_rate"]) * 100)
            fp = round(float(local_stat["first_pass_rate"]) * 100)
            reason = (
                f"Proven in your local ledger: {pct}% approved ({fp}% first-pass) across "
                f"{local_runs} real runs."
            )
        elif requires_budget:
            reason = (
                f"Strong {bucket.replace('_', ' ')} prior ({prior_score:.0f}/100), "
                "but requires setting budget max_cost_usd > 0."
            )
        else:
            reason = str(model.get("benchmark_notes", f"Strong {bucket.replace('_', ' ')} capability."))

        ranked.append(
            {
                "id": model_id,
                "label": str(model.get("label", model_id)),
                "mode": mode,
                "url": str(model.get("url", "")),
                "cost_tier": cost_tier,
                "speed_tier": str(model.get("speed_tier", "medium")),
                "context_k": int(model.get("context_k", 128)),
                "domain_bucket": bucket,
                "score": round(max(0.0, min(100.0, blended)), 1),
                "rank_score": round(rank_score, 2),
                "prior_score": round(prior_score, 1),
                "local_score": local_score,
                "rating_source": rating_source,
                "source_badge": source_badge,
                "requires_budget": requires_budget,
                "reason": reason,
                "recommended_for": list(model.get("recommended_for", [])),
                "ratings": ratings,
                "local_stats": local_stat,
            }
        )

    ranked.sort(key=lambda item: (item["rank_score"], item["score"]), reverse=True)
    top_models = ranked[:top_k]

    # Pick a smart escalation candidate (highest raw capability score different from #1)
    primary = top_models[0] if top_models else None
    escalation_candidates = sorted(ranked, key=lambda x: x["score"], reverse=True)
    escalation = next((m for m in escalation_candidates if not primary or m["id"] != primary["id"]), primary)

    return {
        "domain": domain,
        "domain_bucket": bucket,
        "as_of": as_of,
        "source_note": str(catalog.get("source_note", "")),
        "max_cost_usd": float(max_cost_usd),
        "min_local_runs_for_override": MIN_LOCAL_RUNS_FOR_OVERRIDE,
        "recommended_primary": primary["id"] if primary else "manual_gui:deepseek-free",
        "recommended_escalation": escalation["id"] if escalation else "manual_gui:gemini-4-neon",
        "models": top_models,
    }
