"""Deterministic unit test verifier for Token-Bucket RateLimiter."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location("candidate_rate_limiter", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    mod = _load_module(Path(sys.argv[1]))
    RateLimiter = getattr(mod, "RateLimiter", None)
    if RateLimiter is None:
        print("Missing RateLimiter class.", file=sys.stderr)
        return 1

    # Invalid constructor args
    for bad in [(0, 1.0), (-5, 1.0), (5, 0), (5, -2.0)]:
        try:
            RateLimiter(*bad)
            print(f"Expected ValueError for args {bad}", file=sys.stderr)
            return 1
        except ValueError:
            pass

    rl = RateLimiter(capacity=3.0, refill_rate_per_sec=1.0)
    assert rl.allow(1.0, now=0.0) is True
    assert rl.allow(2.0, now=0.0) is True
    assert rl.allow(1.0, now=0.0) is False
    assert math.isclose(rl.tokens_available(now=0.5), 0.5, abs_tol=1e-6)
    assert rl.allow(1.0, now=1.0) is True
    assert math.isclose(rl.tokens_available(now=100.0), 3.0, abs_tol=1e-6)
    print("Verified RateLimiter: burst, refill, cap clamping, and input validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
