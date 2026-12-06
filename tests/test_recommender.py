"""Unit tests for the two-layer benchmark-informed model recommender."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.engine import OrchestratorEngine
from ai_orchestrator.recommender import map_domain_to_bucket, recommend_models

REPO_ROOT = Path(__file__).resolve().parents[1]
ECON_DIR = REPO_ROOT / "examples" / "microecon_cobb_douglas"


class RecommenderTests(unittest.TestCase):
    def test_domain_bucket_mapping(self) -> None:
        self.assertEqual(map_domain_to_bucket("microeconomics"), "quant_math")
        self.assertEqual(map_domain_to_bucket("quant_finance"), "quant_math")
        self.assertEqual(map_domain_to_bucket("sql"), "coding")
        self.assertEqual(map_domain_to_bucket("json"), "structured_json")
        self.assertEqual(map_domain_to_bucket("unknown_domain"), "writing_general")

    def test_cold_start_respects_zero_budget_and_local_override_after_3_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)

            # Cold start with $0 budget prioritizes free/subscription models over paid APIs
            cold = recommend_models(runs_dir=runs_dir, domain="microeconomics", max_cost_usd=0.0)
            self.assertEqual(cold["domain_bucket"], "quant_math")
            self.assertTrue(all(m["rating_source"] == "public_prior" for m in cold["models"]))
            top_free = cold["models"][0]
            self.assertFalse(top_free["requires_budget"])

            # Complete 3 real first-pass approved runs with manual_gui:qwen-free
            sample = (ECON_DIR / "sample_worker_output.txt").read_text(encoding="utf-8")
            for idx in range(1, 4):
                rid = f"qwen-real-{idx}"
                eng.prepare_run(ECON_DIR / "task.json", run_id=rid, worker="manual_gui:qwen-free", run_kind="real")
                eng.import_response(rid, sample, human_minutes=1.0)
                ver = eng.verify_run(rid)
                self.assertTrue(ver["passed"])
                eng.approve_run(rid)

            # Demo runs should NOT trigger local override
            eng.prepare_run(ECON_DIR / "task.json", run_id="demo-kimi", worker="manual_gui:kimi-free", run_kind="demo")
            eng.import_response("demo-kimi", sample, human_minutes=1.0)
            eng.verify_run("demo-kimi")
            eng.approve_run("demo-kimi")

            warm = recommend_models(runs_dir=runs_dir, domain="microeconomics", max_cost_usd=0.0)
            by_id = {m["id"]: m for m in warm["models"]}
            self.assertEqual(by_id["manual_gui:qwen-free"]["rating_source"], "local_verified")
            self.assertIn("Verified Local Rating (3 runs)", by_id["manual_gui:qwen-free"]["source_badge"])
            self.assertEqual(by_id["manual_gui:kimi-free"]["rating_source"], "public_prior")

    def test_save_and_reload_custom_priors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)
            priors = eng.load_priors()
            priors["as_of"] = "2026-12-06"
            eng.save_priors(priors)
            reloaded = eng.load_priors()
            self.assertEqual(reloaded["as_of"], "2026-12-06")


if __name__ == "__main__":
    unittest.main()
