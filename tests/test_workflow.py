"""End-to-end state machine, immutability, duplicate detection, provenance, and benchmark isolation tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.cli import main

ECON_DIR = Path(__file__).resolve().parents[1] / "examples" / "microecon_cobb_douglas"
QUANT_DIR = Path(__file__).resolve().parents[1] / "examples" / "quant_backtest_validation"


class WorkflowEndToEndTests(unittest.TestCase):
    def test_full_lifecycle_immutability_duplicate_and_short_circuit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"

            # 1. Prepare real run
            self.assertEqual(
                main(["--runs-dir", str(runs_dir), "prepare", "--task", str(ECON_DIR / "task.json"), "--run-id", "live-1"]),
                0,
            )

            # 2. Cannot verify before importing
            self.assertEqual(main(["--runs-dir", str(runs_dir), "verify", "--run-id", "live-1"]), 2)

            # 3. Import syntax-broken (flattened indentation) reply
            bad_indent = Path(tmp) / "bad_indent.txt"
            bad_indent.write_text("```python\ndef generate_question(seed):\nreturn {}\n```\n", encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "live-1",
                        "--response-file", str(bad_indent), "--human-minutes", "2.0",
                    ]
                ),
                0,
            )

            # 4. Immutable attempt: re-importing into the same attempt MUST be blocked
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "live-1",
                        "--response-file", str(ECON_DIR / "sample_worker_output.txt"),
                    ]
                ),
                2,
            )

            # 5. Cannot repair/escalate before verifying the imported artifact
            self.assertEqual(main(["--runs-dir", str(runs_dir), "repair", "--run-id", "live-1"]), 2)

            # 6. Verify fails on syntax AND skips dependent python_script check!
            self.assertEqual(main(["--runs-dir", str(runs_dir), "verify", "--run-id", "live-1"]), 1)
            state = json.loads((runs_dir / "live-1" / "state.json").read_text(encoding="utf-8"))
            checks_by_name = {c["name"]: c for c in state["attempts"][0]["checks"]}
            self.assertEqual(checks_by_name["format_python_syntax"]["status"], "failed")
            self.assertEqual(checks_by_name["deterministic_microecon_math_suite"]["status"], "skipped")
            # Transport corruption must NOT consume implementation_retries_used
            self.assertEqual(state["implementation_retries_used"], 0)
            self.assertEqual(state["transport_retries_used"], 1)

            # 7. Cannot approve unverified artifact
            self.assertEqual(main(["--runs-dir", str(runs_dir), "approve", "--run-id", "live-1"]), 2)

            # 8. Repair opens attempt #2 without escalating
            self.assertEqual(main(["--runs-dir", str(runs_dir), "repair", "--run-id", "live-1"]), 0)

            # 9. Duplicate artifact detection blocks importing identical bad_indent again (exit code 3)
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "live-1",
                        "--response-file", str(bad_indent), "--human-minutes", "5.0",
                    ]
                ),
                3,
            )
            # Duplicate rejection must NOT inflate human_minutes
            state = json.loads((runs_dir / "live-1" / "state.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(state["total_human_minutes"], 2.0)

            # 10. Import valid artifact -> verify -> approve
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "live-1",
                        "--response-file", str(ECON_DIR / "sample_worker_output.txt"),
                        "--human-minutes", "1.5",
                        "--author-worker", "manual_gui:gemini-4-neon",
                    ]
                ),
                0,
            )
            self.assertEqual(main(["--runs-dir", str(runs_dir), "verify", "--run-id", "live-1"]), 0)
            self.assertEqual(main(["--runs-dir", str(runs_dir), "approve", "--run-id", "live-1"]), 0)

            # 11. Provenance accurately credits gemini-4-neon while preserving origin deepseek-free
            state = json.loads((runs_dir / "live-1" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"], "approved")
            self.assertEqual(state["origin_worker"], "manual_gui:deepseek-free")
            self.assertEqual(state["approved_author_worker"], "manual_gui:gemini-4-neon")

            # 12. Diff and Export commands work
            self.assertEqual(main(["--runs-dir", str(runs_dir), "diff", "--run-id", "live-1", "1", "2"]), 0)
            export_dir = Path(tmp) / "exported"
            self.assertEqual(
                main(["--runs-dir", str(runs_dir), "export", "--run-id", "live-1", "--dest-dir", str(export_dir)]),
                0,
            )
            self.assertTrue((export_dir / "live-1_cobb_douglas_generator.py").exists())

    def test_demo_runs_excluded_from_real_benchmarks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "prepare",
                        "--task", str(ECON_DIR / "task.json"),
                        "--run-id", "demo-1", "--run-kind", "demo",
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "demo-1",
                        "--response-file", str(ECON_DIR / "sample_worker_output.txt"), "--human-minutes", "0",
                    ]
                ),
                0,
            )
            self.assertEqual(main(["--runs-dir", str(runs_dir), "verify", "--run-id", "demo-1"]), 0)
            self.assertEqual(main(["--runs-dir", str(runs_dir), "approve", "--run-id", "demo-1"]), 0)

            from ai_orchestrator.ledger import summarize_runs

            real_only = summarize_runs(runs_dir)
            self.assertEqual(real_only["total_runs"], 0)
            self.assertEqual(real_only["excluded_demo_or_test_runs"], 1)

    def test_second_workload_quant_backtest_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runs_dir = Path(tmp) / "runs"
            self.assertEqual(
                main(["--runs-dir", str(runs_dir), "prepare", "--task", str(QUANT_DIR / "task.json"), "--run-id", "q-1"]),
                0,
            )
            self.assertEqual(
                main(
                    [
                        "--runs-dir", str(runs_dir), "import", "--run-id", "q-1",
                        "--response-file", str(QUANT_DIR / "sample_worker_output.txt"),
                    ]
                ),
                0,
            )
            self.assertEqual(main(["--runs-dir", str(runs_dir), "verify", "--run-id", "q-1"]), 0)
            self.assertEqual(main(["--runs-dir", str(runs_dir), "approve", "--run-id", "q-1"]), 0)


if __name__ == "__main__":
    unittest.main()
