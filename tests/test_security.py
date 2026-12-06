"""Security guardrail unit tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ai_orchestrator.security import (
    BEGIN_MARKER,
    END_MARKER,
    check_spend_limit,
    extract_untrusted_artifact,
    redact_secrets,
    safe_resolve_under,
    validate_localhost_request,
)


class SecurityControlTests(unittest.TestCase):
    def test_path_traversal_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self.assertRaises(ValueError):
                safe_resolve_under(base, "../outside.txt")
            with self.assertRaises(ValueError):
                safe_resolve_under(base, "/etc/passwd")

    def test_secret_redaction(self) -> None:
        raw = "Authorization: sk-1234567890abcdef123456 and api_key=supersecretvalue12345"
        cleaned = redact_secrets(raw)
        self.assertNotIn("sk-1234567890abcdef123456", cleaned)
        self.assertNotIn("supersecretvalue12345", cleaned)
        self.assertIn("[REDACTED_SECRET]", cleaned)

    def test_spend_cap_and_approval_gate(self) -> None:
        with self.assertRaises(PermissionError):
            check_spend_limit(0.0, 0.10, max_cost_usd=0.05, require_approval_above_usd=0.02)
        with self.assertRaises(PermissionError):
            check_spend_limit(0.0, 0.08, max_cost_usd=1.00, require_approval_above_usd=0.05, approved=False)
        check_spend_limit(0.0, 0.08, max_cost_usd=1.00, require_approval_above_usd=0.05, approved=True)

    def test_localhost_csrf_and_origin_protection(self) -> None:
        ok, _ = validate_localhost_request("127.0.0.1:8765", "http://127.0.0.1:8765", "tok123", "tok123")
        self.assertTrue(ok)
        ok_bad_origin, _ = validate_localhost_request("127.0.0.1:8765", "https://evil.example", "tok123", "tok123")
        self.assertFalse(ok_bad_origin)
        ok_bad_tok, _ = validate_localhost_request("127.0.0.1:8765", "http://127.0.0.1:8765", "wrong", "tok123")
        self.assertFalse(ok_bad_tok)

    def test_legacy_extract_artifact_compatibility(self) -> None:
        payload = f"Preamble\n{BEGIN_MARKER}\n```python\nx = 1\n```\n{END_MARKER}\nPostscript"
        self.assertEqual(extract_untrusted_artifact(payload, "python_module"), "x = 1")


if __name__ == "__main__":
    unittest.main()
