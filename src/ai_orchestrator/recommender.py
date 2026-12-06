"""Two-layer benchmark-informed model recommender with 4-Quadrant routing & prior freshness guard."""

from __future__ import annotations

import json
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

from ai_orchestrator.ledger import summarize_runs

MIN_LOCAL_RUNS_FOR_OVERRIDE = 3
STALE_PRIOR_DAYS = 45
QUALITY_QUADRANT_THRESHOLD = 85.0
EFFICIENCY_QUADRANT_THRESHOLD = 80.0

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

# Backward compatibility map for v0.2/v0.3 legacy worker IDs
LEGACY_WORKER_ALIASES: dict[str, str] = {
    "manual_gui:deepseek-free": "manual_gui:deepseek-v3",
    "manual_gui:gemini-4-neon": "manual_gui:gemini-2.5-pro",
    "manual_gui:chatgpt-plus": "manual_gui:openai-gpt-4o",
    "manual_gui:qwen-free": "manual_gui:qwen-2.5-coder-32b",
    "manual_gui:kimi-free": "manual_gui:kimi-web-auto",
    "openai_compat:deepseek-flash": "openai_compat:deepseek-v3-api",
    "openai_compat:ollama-local": "openai_compat:ollama-qwen2.5-coder-14b",
}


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


def _compute_local_quality(worker_stat: dict[str, Any]) -> float:
    runs = max(1, int(worker_stat.get("runs", 0)))
    acceptance = float(worker_stat.get("acceptance_rate", 0.0))
    first_pass = float(worker_stat.get("first_pass_rate", 0.0))
    transport_fails = int(worker_stat.get("transport_failures", 0))
    impl_fails = int(worker_stat.get("impl_failures", 0))
    reliability_penalty = min(20.0, (transport_fails * 4.0 + impl_fails * 6.0) / runs)
    raw = (first_pass * 55.0) + (acceptance * 45.0) - reliability_penalty
    return round(max(0.0, min(100.0, raw)), 1)


def _compute_local_efficiency(worker_stat: dict[str, Any]) -> float:
    cost = worker_stat.get("cost_per_approved_usd")
    if cost is None:
        return 40.0
    # $0.00 -> 98, $0.50 -> 88, $1.50 -> 72, $4.00+ -> 35
    score = 98.0 - (float(cost) * 16.0)
    return round(max(20.0, min(99.0, score)), 1)


def classify_quadrant(quality_score: float, efficiency_score: float) -> tuple[str, str]:
    high_q = quality_score >= QUALITY_QUADRANT_THRESHOLD
    high_e = efficiency_score >= EFFICIENCY_QUADRANT_THRESHOLD
    if high_q and high_e:
        return "champion", "Best Quadrant (Champion)"
    if high_q and not high_e:
        return "heavy_hitter", "Heavy Hitter (Escalation)"
    if not high_q and high_e:
        return "fast_draft", "Fast Draft"
    return "avoid", "Low ROI"


def _compute_freshness(as_of: str) -> tuple[int | None, bool]:
    try:
        parsed = date.fromisoformat(as_of[:10])
        age = max(0, (date.today() - parsed).days)
        return age, age > STALE_PRIOR_DAYS
    except ValueError:
        return None, False


def recommend_models(
    runs_dir: Path,
    domain: str = "general",
    max_cost_usd: float = 0.0,
    hourly_rate: float = 25.0,
    include_kinds: tuple[str, ...] = ("real", "benchmark"),
    prefer_automated: bool = False,
    cost_tier_filter: str = "all",
    goal: str = "balanced",
    top_k: int = 16,
) -> dict[str, Any]:
    """Rank models into 4 Quadrants using dated public priors blended with our own verified benchmark/real ledger."""
    catalog = load_priors(runs_dir)
    as_of = str(catalog.get("as_of", "unknown"))
    age_days, is_stale = _compute_freshness(as_of)
    bucket = map_domain_to_bucket(domain)
    report = summarize_runs(runs_dir, human_hourly_rate_usd=hourly_rate, include_kinds=include_kinds)

    # Index local stats by canonical ID (supporting v0.2/v0.3 legacy aliases too)
    local_by_worker: dict[str, dict[str, Any]] = {}
    for row in report.get("by_worker", []):
        wk = row["worker"]
        canonical = LEGACY_WORKER_ALIASES.get(wk, wk)
        local_by_worker[wk] = row
        if canonical not in local_by_worker:
            local_by_worker[canonical] = row

    ranked: list[dict[str, Any]] = []
    for model in catalog.get("models", []):
        model_id = str(model["id"])
        cost_tier = str(model.get("cost_tier", "free_web"))
        if cost_tier_filter != "all" and cost_tier != cost_tier_filter:
            continue

        ratings = model.get("ratings", {})
        prior_quality = float(ratings.get(bucket, ratings.get("writing_general", 75.0)))
        prior_efficiency = float(model.get("efficiency_prior", 85.0))
        mode = str(model.get("mode", "manual"))
        requires_budget = (goal == "free_only" or (goal == "balanced" and max_cost_usd <= 0.0)) and cost_tier not in FREE_COST_TIERS

        local_stat = local_by_worker.get(model_id)
        local_runs = int(local_stat["runs"]) if local_stat else 0
        local_quality: float | None = None
        local_efficiency: float | None = None
        if local_stat and local_runs > 0:
            local_quality = _compute_local_quality(local_stat)
            local_efficiency = _compute_local_efficiency(local_stat)

        if local_quality is not None and local_runs >= MIN_LOCAL_RUNS_FOR_OVERRIDE:
            w = min(0.85, local_runs / (local_runs + 2.0))
            quality = (local_quality * w) + (prior_quality * (1.0 - w))
            efficiency = ((local_efficiency or prior_efficiency) * w) + (prior_efficiency * (1.0 - w))
            source_badge = f"Our Benchmark ({local_runs} runs)"
            rating_source = "local_verified"
        elif local_quality is not None and local_runs > 0:
            w = 0.30 * (local_runs / MIN_LOCAL_RUNS_FOR_OVERRIDE)
            quality = (local_quality * w) + (prior_quality * (1.0 - w))
            efficiency = ((local_efficiency or prior_efficiency) * w) + (prior_efficiency * (1.0 - w))
            source_badge = f"Prior + {local_runs} Local Run{'s' if local_runs != 1 else ''}"
            rating_source = "blended_early"
        else:
            quality = prior_quality
            efficiency = prior_efficiency
            source_badge = f"Public Prior ({as_of})"
            rating_source = "public_prior"

        quality = round(max(0.0, min(100.0, quality)), 1)
        efficiency = round(max(0.0, min(100.0, efficiency)), 1)
        quadrant, quadrant_label = classify_quadrant(quality, efficiency)

        # Composite score tailored to user's optimization goal
        if goal == "max_quality":
            quadrant_bonus = 8.0 if quadrant in {"champion", "heavy_hitter"} else 0.0
            rank_score = (quality * 0.88) + (efficiency * 0.12) + quadrant_bonus
        else:
            quadrant_bonus = 12.0 if quadrant == "champion" else (4.0 if quadrant == "heavy_hitter" else 0.0)
            rank_score = (quality * 0.65) + (efficiency * 0.35) + quadrant_bonus
        if requires_budget:
            rank_score -= 18.0
        if prefer_automated and mode == "automated":
            rank_score += 6.0

        if rating_source == "local_verified" and local_stat:
            pct = round(float(local_stat["acceptance_rate"]) * 100)
            fp = round(float(local_stat["first_pass_rate"]) * 100)
            reason = f"Verified in your benchmark ledger: {pct}% approved ({fp}% first-pass) across {local_runs} runs."
        elif requires_budget:
            reason = f"Strong {bucket.replace('_', ' ')} score ({quality:.0f}/100), requires setting budget > $0."
        else:
            reason = str(model.get("benchmark_notes", f"Strong {bucket.replace('_', ' ')} performance."))

        ranked.append(
            {
                "id": model_id,
                "label": str(model.get("label", model_id)),
                "provider_brand": str(model.get("provider_brand", "AI")),
                "brand_color": str(model.get("brand_color", "#2563eb")),
                "mode": mode,
                "url": str(model.get("url", "")),
                "web_picker_hint": str(model.get("web_picker_hint", "")),
                "cost_tier": cost_tier,
                "speed_tier": str(model.get("speed_tier", "medium")),
                "reasoning_tier": str(model.get("reasoning_tier", "fast")),
                "context_k": int(model.get("context_k", 128)),
                "domain_bucket": bucket,
                "score": quality,
                "quality_score": quality,
                "efficiency_score": efficiency,
                "quadrant": quadrant,
                "quadrant_label": quadrant_label,
                "rank_score": round(rank_score, 2),
                "prior_score": round(prior_quality, 1),
                "local_score": local_quality,
                "rating_source": rating_source,
                "source_badge": source_badge,
                "requires_budget": requires_budget,
                "reason": reason,
                "recommended_for": list(model.get("recommended_for", [])),
                "ratings": ratings,
                "local_stats": local_stat,
            }
        )

    ranked.sort(key=lambda item: (item["rank_score"], item["quality_score"]), reverse=True)
    top_models = ranked[:top_k]

    # Auto-pick primary: max_quality picks highest overall quality (Champion or Heavy Hitter); balanced picks Best Quadrant Champion
    if goal == "max_quality":
        eligible = [m for m in ranked if m["quadrant"] in {"champion", "heavy_hitter"}]
        primary = eligible[0] if eligible else (top_models[0] if top_models else None)
    else:
        champions = [m for m in ranked if m["quadrant"] == "champion" and not m["requires_budget"]]
        primary = champions[0] if champions else (top_models[0] if top_models else None)

    # Auto-pick escalation from highest quality Heavy Hitter or next-highest quality model
    heavy = sorted(
        [m for m in ranked if not primary or m["id"] != primary["id"]],
        key=lambda x: (x["quadrant"] == "heavy_hitter", x["quality_score"]),
        reverse=True,
    )
    escalation = heavy[0] if heavy else primary

    return {
        "domain": domain,
        "goal": goal,
        "domain_bucket": bucket,
        "as_of": as_of,
        "prior_age_days": age_days,
        "priors_stale": is_stale,
        "stale_threshold_days": STALE_PRIOR_DAYS,
        "quality_threshold": QUALITY_QUADRANT_THRESHOLD,
        "efficiency_threshold": EFFICIENCY_QUADRANT_THRESHOLD,
        "source_note": str(catalog.get("source_note", "")),
        "max_cost_usd": float(max_cost_usd),
        "min_local_runs_for_override": MIN_LOCAL_RUNS_FOR_OVERRIDE,
        "recommended_primary": primary["id"] if primary else "manual_gui:deepseek-v3",
        "recommended_primary_quadrant": primary["quadrant_label"] if primary else "Best Quadrant (Champion)",
        "recommended_escalation": escalation["id"] if escalation else "manual_gui:gemini-2.5-pro",
        "models": top_models,
    }
