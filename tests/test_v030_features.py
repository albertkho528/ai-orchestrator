"""Integration tests for v0.3.0 features: static assets, strict CSP, recommender API, auto_run, and starter packs."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace

from ai_orchestrator.cli import main as cli_main
from ai_orchestrator.dashboard import create_server
from ai_orchestrator.engine import OrchestratorEngine

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_DIR = REPO_ROOT / "examples"


class V030FeatureTests(unittest.TestCase):
    def test_static_assets_strict_csp_and_recommender_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(
                runs_dir=Path(tmp) / "runs",
                workspace_root=REPO_ROOT,
                host="127.0.0.1",
                port=0,
            )
            port = server.server_address[1]
            base = f"http://127.0.0.1:{port}"
            token = server.session_token
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                # 1. Index serves strict CSP header and meta session token
                with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    csp = resp.headers.get("Content-Security-Policy", "")
                    self.assertIn("script-src 'self'", csp)
                    self.assertIn("frame-ancestors 'none'", csp)
                    html = resp.read().decode("utf-8")
                    self.assertIn(token, html)

                # 2. Static CSS and JS load cleanly with zero untrusted innerHTML in app.js
                with urllib.request.urlopen(f"{base}/static/styles.css", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("prefers-reduced-motion", resp.read().decode("utf-8"))

                with urllib.request.urlopen(f"{base}/static/app.js", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    js_src = resp.read().decode("utf-8")
                    self.assertNotIn("innerHTML", js_src)

                # 3. Recommendations endpoint
                with urllib.request.urlopen(f"{base}/api/recommendations?domain=coding&max_cost=0&top_k=3", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    rec = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(rec["domain_bucket"], "coding")
                    self.assertEqual(len(rec["models"]), 3)

                # 4. Priors GET + POST
                with urllib.request.urlopen(f"{base}/api/priors", timeout=5) as resp:
                    priors = json.loads(resp.read().decode("utf-8"))
                priors["as_of"] = "2026-12-06"
                req = urllib.request.Request(
                    f"{base}/api/priors",
                    data=json.dumps(priors).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Orchestrator-Token": token},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    saved = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(saved["as_of"], "2026-12-06")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_auto_run_repair_loop_passes_on_second_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)
            task_dir = EXAMPLES_DIR / "python_unit_test_task"
            eng.prepare_run(task_dir / "task.json", run_id="auto-rl-1", worker="openai_compat:ollama-local")

            good_code = (task_dir / "sample_worker_output.txt").read_text(encoding="utf-8")
            bad_code = "```python\nclass RateLimiter:\n    def __init__(self, c, r): pass\n```"
            calls = {"count": 0}

            def mock_factory(worker_id: str, provider: dict | None):
                class _Adapter:
                    def execute(self, prompt: str):
                        calls["count"] += 1
                        txt = bad_code if calls["count"] == 1 else good_code
                        return SimpleNamespace(raw_text=txt, api_cost_usd=0.0, worker=worker_id)

                return _Adapter()

            res = eng.auto_run("auto-rl-1", auto_approve=True, adapter_factory=mock_factory)
            self.assertEqual(calls["count"], 2)
            self.assertEqual(res["state"]["status"], "approved")
            self.assertEqual(len(res["state"]["attempts"]), 2)

    def test_three_new_universal_starter_packs_pass_end_to_end(self) -> None:
        packs = [
            ("sql_query_validation", "sql-1"),
            ("json_schema_extraction", "json-1"),
            ("python_unit_test_task", "py-1"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            eng = OrchestratorEngine(runs_dir=Path(tmp) / "runs", workspace_root=REPO_ROOT)
            for folder, rid in packs:
                pdir = EXAMPLES_DIR / folder
                eng.prepare_run(pdir / "task.json", run_id=rid, run_kind="real")
                sample = (pdir / "sample_worker_output.txt").read_text(encoding="utf-8")
                eng.import_response(rid, sample, human_minutes=1.0)
                ver = eng.verify_run(rid)
                self.assertTrue(ver["passed"], f"Starter pack {folder} failed: {ver['checks']}")
                app = eng.approve_run(rid)
                self.assertEqual(app["state"]["status"], "approved")

    def test_cli_recommend_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli_main(["--runs-dir", str(Path(tmp) / "runs"), "--json", "recommend", "--domain", "coding"])
            self.assertEqual(rc, 0)


    def test_interactive_demo_and_builtin_benchmark_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            eng = OrchestratorEngine(runs_dir=runs_dir, workspace_root=REPO_ROOT)

            # 1. Interactive 30-second demo
            demo = eng.start_interactive_demo()
            self.assertEqual(demo["state"]["run_kind"], "demo")
            self.assertTrue(demo["sample_output"])

            # 2. Built-in Benchmark Suite with mock automated worker across 2 tasks
            t1 = EXAMPLES_DIR / "sql_query_validation" / "task.json"
            t2 = EXAMPLES_DIR / "json_schema_extraction" / "task.json"
            samples = {
                "sql": (EXAMPLES_DIR / "sql_query_validation" / "sample_worker_output.txt").read_text(encoding="utf-8"),
                "json": (EXAMPLES_DIR / "json_schema_extraction" / "sample_worker_output.txt").read_text(encoding="utf-8"),
            }

            def mock_factory(worker_id: str, provider: dict | None):
                class _Adapter:
                    def execute(self, prompt: str):
                        txt = samples["sql"] if "SQLite" in prompt else samples["json"]
                        return SimpleNamespace(raw_text=txt, api_cost_usd=0.0, worker=worker_id)

                return _Adapter()

            bench = eng.run_benchmark_suite(
                workers=["openai_compat:ollama-qwen2.5-coder-14b"],
                task_paths=[t1, t2],
                adapter_factory=mock_factory,
            )
            self.assertEqual(bench["tasks_count"], 2)
            self.assertTrue(all(r["status"] == "approved" for r in bench["runs"]))
            self.assertEqual(bench["quadrant_summary"]["recommended_primary_quadrant"], "Best Quadrant (Champion)")


    def test_frontend_js_syntax_and_dom_id_parity(self) -> None:
        import re
        import shutil
        import subprocess

        html = (REPO_ROOT / "src" / "ai_orchestrator" / "static" / "index.html").read_text(encoding="utf-8")
        js_path = REPO_ROOT / "src" / "ai_orchestrator" / "static" / "app.js"
        js = js_path.read_text(encoding="utf-8")

        html_ids = set(re.findall(r'id="([^"]+)"', html))
        js_ids = set(re.findall(r'\$\("([^"]+)"\)', js))
        self.assertEqual(sorted(js_ids - html_ids), [], "app.js references missing HTML IDs")

        if shutil.which("node"):
            proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
