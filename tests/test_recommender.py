"""Unit tests for the two-layer 4-Quadrant benchmark recommender."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.engine import OrchestratorEngine
from ai_orchestrator.recommender import classify_quadrant, map_domain_to_bucket, recommend_models

REPO_ROOT = Path(__file__).resolve().parents[1]
ECON_DIR = REPO_ROOT / "examples" / "microecon_cobb_douglas"


class RecommenderTests(unittest.TestCase):
    def test_domain_bucket_mapping(self) -> None:
        self.assertEqual(map_domain_to_bucket("microeconomics"), "quant_math")
        self.assertEqual(map_domain_to_bucket("quant_finance"), "quant_math")
        self.assertEqual(map_domain_to_bucket("sql"), "coding")
        self.assertEqual(map_domain_to_bucket("json"), "structured_json")
        self.assertEqual(map_domain_to_bucket("unknown_domain"), "writing_general")

    def test_four_quadrant_classification(self) -> None:
        self.assertEqual(classify_quadrant(92, 90)[0], "champion")
        self.assertEqual(classify_quadrant(95, 62)[0], "heavy_hitter")
        self.assertEqual(classify_quadrant(78, 95)[0], "fast_draft")
        self.assertEqual(classify_quadrant(70, 60)[0], "avoid")

    def test_cold_start_picks_best_quadrant_and_local_override_after_3_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)

            cold = recommend_models(runs_dir=runs_dir, domain="microeconomics", max_cost_usd=0.0)
            self.assertEqual(cold["domain_bucket"], "quant_math")
            self.assertGreaterEqual(len(cold["models"]), 14)
            self.assertEqual(cold["recommended_primary_quadrant"], "Best Quadrant (Champion)")

            # Complete 3 real first-pass approved runs with Qwen 2.5 Coder 32B
            sample = (ECON_DIR / "sample_worker_output.txt").read_text(encoding="utf-8")
            for idx in range(1, 4):
                rid = f"qwen-real-{idx}"
                eng.prepare_run(ECON_DIR / "task.json", run_id=rid, worker="manual_gui:qwen-2.5-coder-32b", run_kind="real")
                eng.import_response(rid, sample, human_minutes=1.0)
                ver = eng.verify_run(rid)
                self.assertTrue(ver["passed"])
                eng.approve_run(rid)

            # Demo runs should NOT trigger local override
            eng.prepare_run(ECON_DIR / "task.json", run_id="demo-kimi", worker="manual_gui:kimi-web-auto", run_kind="demo")
            eng.import_response("demo-kimi", sample, human_minutes=1.0)
            eng.verify_run("demo-kimi")
            eng.approve_run("demo-kimi")

            warm = recommend_models(runs_dir=runs_dir, domain="microeconomics", max_cost_usd=0.0)
            by_id = {m["id"]: m for m in warm["models"]}
            self.assertEqual(by_id["manual_gui:qwen-2.5-coder-32b"]["rating_source"], "local_verified")
            self.assertIn("Our Benchmark (3 runs)", by_id["manual_gui:qwen-2.5-coder-32b"]["source_badge"])
            self.assertEqual(by_id["manual_gui:kimi-web-auto"]["rating_source"], "public_prior")

    def test_save_and_reload_custom_priors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)
            priors = eng.load_priors()
            priors["as_of"] = "2026-12-06"
            eng.save_priors(priors)
            reloaded = eng.load_priors()
            self.assertEqual(reloaded["as_of"], "2026-12-06")


    def test_max_quality_goal_picks_highest_quality_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            rec = recommend_models(runs_dir=runs_dir, domain="coding", max_cost_usd=0.0, goal="max_quality")
            self.assertEqual(rec["goal"], "max_quality")
            # Claude 3.7 Sonnet (96) or Gemini 2.5 Pro (95) should lead without budget penalty
            self.assertIn(rec["recommended_primary"], {"manual_gui:claude-3.7-sonnet", "manual_gui:gemini-2.5-pro"})


if __name__ == "__main__":
    unittest.main()
