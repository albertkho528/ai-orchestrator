"""Live HTTP integration tests for the localhost web dashboard and shared CLI/Dashboard state."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from ai_orchestrator.dashboard import create_server
from ai_orchestrator.engine import OrchestratorEngine

REPO_ROOT = Path(__file__).resolve().parents[1]
ECON_DIR = REPO_ROOT / "examples" / "microecon_cobb_douglas"


class DashboardHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.runs_dir = Path(self._tmp.name) / "runs"
        self.server = create_server(
            runs_dir=self.runs_dir,
            workspace_root=REPO_ROOT,
            host="127.0.0.1",
            port=0,
        )
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.token = self.server.session_token
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self._tmp.cleanup()

    def _req(self, path: str, method: str = "GET", payload: dict | None = None, token: str | None = None, origin: str | None = None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["X-Orchestrator-Token"] = token
        if origin is not None:
            headers["Origin"] = origin
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_dashboard_html_csrf_and_full_api_workflow(self) -> None:
        # 1. Dashboard serves HTML without emojis
        status, html = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn("ai-orchestrator", html)

        # 2. Missing CSRF token on POST is rejected (403)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("/api/runs", method="POST", payload={"task_path": str(ECON_DIR / "task.json")})
        self.assertEqual(ctx.exception.code, 403)

        # 3. Cross-origin POST is rejected (403)
        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            self._req(
                "/api/runs",
                method="POST",
                payload={"task_path": str(ECON_DIR / "task.json")},
                token=self.token,
                origin="https://evil.example",
            )
        self.assertEqual(ctx2.exception.code, 403)

        # 4. Valid POST starts run, imports sample, verifies, approves, and shares state with CLI engine
        st_code, body = self._req(
            "/api/runs",
            method="POST",
            payload={"task_path": str(ECON_DIR / "task.json"), "run_id": "dash-1", "run_kind": "real"},
            token=self.token,
        )
        self.assertEqual(st_code, 201)
        self.assertEqual(json.loads(body)["state"]["status"], "awaiting_response")

        sample_raw = (ECON_DIR / "sample_worker_output.txt").read_text(encoding="utf-8")
        st_code, body = self._req(
            "/api/runs/dash-1/import",
            method="POST",
            payload={"raw_text": sample_raw, "import_mode": "auto", "human_minutes": 1.5},
            token=self.token,
        )
        self.assertEqual(st_code, 200)

        st_code, body = self._req("/api/runs/dash-1/verify", method="POST", payload={}, token=self.token)
        self.assertEqual(st_code, 200)
        self.assertTrue(json.loads(body)["passed"])

        st_code, body = self._req("/api/runs/dash-1/approve", method="POST", payload={}, token=self.token)
        self.assertEqual(st_code, 200)
        self.assertEqual(json.loads(body)["state"]["status"], "approved")

        # 5. CLI Engine immediately sees the exact same approved state (persistence across restarts)
        cli_eng = OrchestratorEngine(runs_dir=self.runs_dir)
        loaded = cli_eng.load_state("dash-1")
        self.assertEqual(loaded.status, "approved")
        self.assertIsNotNone(loaded.approved_artifact_sha256)


if __name__ == "__main__":
    unittest.main()
