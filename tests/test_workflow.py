"""End-to-end tests for the manual GUI -> verify -> repair -> escalate -> approve lifecycle."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.cli import main

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "microecon_cobb_douglas"


class WorkflowEndToEndTests(unittest.TestCase):
    def test_full_manual_repair_and_approval_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            bad_reply = Path(tmp) / "bad_reply.txt"
            bad_reply.write_text(
                "<<<AI_ORCHESTRATOR_ARTIFACT_BEGIN>>>\n"
                "def generate_question(seed, difficulty='standard'):\n"
                "    return {'broken': True}\n"
                "<<<AI_ORCHESTRATOR_ARTIFACT_END>>>\n",
                encoding="utf-8",
            )

            # 1. Prepare initial worker prompt
            rc = main(
                [
                    "--runs-dir",
                    str(runs_dir),
                    "prepare",
                    "--task",
                    str(EXAMPLE_DIR / "task.json"),
                    "--run-id",
                    "econ-test-1",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((runs_dir / "econ-test-1" / "attempt_01_prompt.md").exists())

            # 2. Import bad worker response
            rc = main(
                [
                    "--runs-dir",
                    str(runs_dir),
                    "import",
                    "--run-id",
                    "econ-test-1",
                    "--response-file",
                    str(bad_reply),
                    "--human-minutes",
                    "1.5",
                ]
            )
            self.assertEqual(rc, 0)

            # 3. Verify fails deterministically
            rc = main(["--runs-dir", str(runs_dir), "verify", "--run-id", "econ-test-1"])
            self.assertEqual(rc, 1)

            # 4. Approving an unverified attempt must be blocked
            rc = main(["--runs-dir", str(runs_dir), "approve", "--run-id", "econ-test-1"])
            self.assertEqual(rc, 2)

            # 5. Generate repair prompt
            rc = main(["--runs-dir", str(runs_dir), "repair", "--run-id", "econ-test-1"])
            self.assertEqual(rc, 0)
            self.assertTrue((runs_dir / "econ-test-1" / "attempt_02_repair_prompt.md").exists())

            # 6. Import valid worker response
            rc = main(
                [
                    "--runs-dir",
                    str(runs_dir),
                    "import",
                    "--run-id",
                    "econ-test-1",
                    "--response-file",
                    str(EXAMPLE_DIR / "sample_worker_output.txt"),
                    "--human-minutes",
                    "1.0",
                ]
            )
            self.assertEqual(rc, 0)

            # 7. Verify passes
            rc = main(["--runs-dir", str(runs_dir), "verify", "--run-id", "econ-test-1"])
            self.assertEqual(rc, 0)

            # 8. Approve deliverable
            rc = main(["--runs-dir", str(runs_dir), "approve", "--run-id", "econ-test-1"])
            self.assertEqual(rc, 0)
            approved = runs_dir / "approved" / "econ-test-1_cobb_douglas_generator.py"
            self.assertTrue(approved.exists())

            # 9. Audit ledger & state metrics
            state = json.loads((runs_dir / "econ-test-1" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"], "approved")
            self.assertAlmostEqual(state["total_human_minutes"], 2.5)
            self.assertTrue((runs_dir / "audit_ledger.jsonl").exists())

    def test_escalation_after_max_retries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            bad_reply = Path(tmp) / "bad.txt"
            bad_reply.write_text(
                "```python\ndef generate_question(seed): return {}\n```\n",
                encoding="utf-8",
            )
            main(
                [
                    "--runs-dir",
                    str(runs_dir),
                    "prepare",
                    "--task",
                    str(EXAMPLE_DIR / "task.json"),
                    "--run-id",
                    "esc-1",
                ]
            )
            for _ in range(3):
                main(
                    [
                        "--runs-dir",
                        str(runs_dir),
                        "import",
                        "--run-id",
                        "esc-1",
                        "--response-file",
                        str(bad_reply),
                    ]
                )
                main(["--runs-dir", str(runs_dir), "verify", "--run-id", "esc-1"])
                main(["--runs-dir", str(runs_dir), "repair", "--run-id", "esc-1"])

            state = json.loads((runs_dir / "esc-1" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"], "escalated")
            self.assertEqual(state["active_worker"], "manual_gui:gemini-4-neon")


if __name__ == "__main__":
    unittest.main()
