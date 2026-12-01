"""Direct verification test of the Intermediate Microeconomics example."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.security import extract_untrusted_artifact

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "microecon_cobb_douglas"


class MicroeconExampleTests(unittest.TestCase):
    def test_sample_output_passes_math_verifier(self) -> None:
        raw = (EXAMPLE_DIR / "sample_worker_output.txt").read_text(encoding="utf-8")
        code = extract_untrusted_artifact(raw, "python_module")
        with tempfile.TemporaryDirectory() as tmp:
            mod_file = Path(tmp) / "cobb_douglas_generator.py"
            mod_file.write_text(code, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(EXAMPLE_DIR / "verify_generator.py"), str(mod_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
