"""Regression tests reproducing real Windows + DeepSeek/Gemini formatting & transport failures."""

from __future__ import annotations

import unittest

from ai_orchestrator.transport import extract_artifact


class TransportRegressionTests(unittest.TestCase):
    def test_windows_powershell_bom_and_crlf_preserved(self) -> None:
        raw = "\ufeff```python\r\ndef f(x):\r\n    return x + 1\r\n```\r\n"
        rep = extract_artifact(raw, "python_module", mode="auto")
        self.assertTrue(rep.success)
        self.assertTrue(rep.bom_stripped)
        self.assertTrue(rep.crlf_normalized)
        self.assertEqual(rep.artifact_text, "def f(x):\n    return x + 1")

    def test_detects_deepseek_gemini_flattened_indentation_corruption(self) -> None:
        # Exact failure class observed in live testing: rendered chat flattened indentation
        corrupted = (
            "```python\n"
            "def generate_question(seed: int):\n"
            "rng = seed + 1\n"
            "return {'seed': rng}\n"
            "```\n"
        )
        rep = extract_artifact(corrupted, "python_module", mode="auto")
        self.assertTrue(rep.success)
        self.assertTrue(rep.corruption_suspected)
        self.assertEqual(rep.failure_category, "markdown_corruption")
        # Must NEVER silently rewrite Python indentation!
        self.assertIn("\nrng = seed + 1\n", rep.artifact_text or "")

    def test_detects_smart_quotes_and_nbsp_corruption(self) -> None:
        corrupted = "def f():\n\u00a0\u00a0\u00a0\u00a0return \u201chello\u201d\n"
        rep = extract_artifact(corrupted, "python_module", mode="raw")
        self.assertTrue(rep.success)
        self.assertTrue(rep.corruption_suspected)
        self.assertTrue(any("Smart/curly" in w for w in rep.warnings))
        self.assertTrue(any("Non-breaking" in w for w in rep.warnings))

    def test_detects_truncated_fence_and_placeholder_comments(self) -> None:
        truncated = "```python\ndef f():\n    # rest of code unchanged\n    return 1\n"
        rep = extract_artifact(truncated, "python_module", mode="auto")
        self.assertTrue(rep.truncated)

    def test_detects_ambiguous_multiple_blocks_and_supports_block_index(self) -> None:
        multi = (
            "```python\n"
            "def helper_a():\n    a = 1\n    b = 2\n    c = 3\n    return a + b + c\n"
            "```\n"
            "And tests:\n"
            "```python\n"
            "def test_a():\n    x = 1\n    y = 2\n    z = 3\n    assert x + y + z == 6\n"
            "```\n"
        )
        rep_auto = extract_artifact(multi, "python_module", mode="auto")
        self.assertTrue(rep_auto.ambiguous_blocks)
        self.assertEqual(rep_auto.block_count, 2)
        rep_pick = extract_artifact(multi, "python_module", mode="fenced", block_index=0)
        self.assertIn("def helper_a", rep_pick.artifact_text or "")

    def test_raw_mode_preserves_exact_source_without_delimiters(self) -> None:
        raw_py = "def add(a: int, b: int) -> int:\n    return a + b\n"
        rep = extract_artifact(raw_py, "python_module", mode="raw")
        self.assertTrue(rep.success)
        self.assertEqual(rep.mode_used, "raw")
        self.assertEqual(rep.artifact_text, raw_py.rstrip("\n"))


if __name__ == "__main__":
    unittest.main()
