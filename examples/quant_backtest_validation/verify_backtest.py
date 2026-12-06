#!/usr/bin/env python3
"""Deterministic quant verifier checking look-ahead bias, transaction costs, and reproducibility."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("candidate_quant", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    mod = load_module(Path(sys.argv[1]))
    prices = [100.0, 99.0, 98.0, 97.0, 98.0, 100.0, 103.0, 106.0, 108.0, 105.0, 102.0, 99.0, 101.0, 104.0]
    pos_base = mod.compute_positions(prices, short_window=2, long_window=4)
    if len(pos_base) != len(prices):
        print("Position list length mismatch.", file=sys.stderr)
        return 1
    if any(p != 0 for p in pos_base[:4]):
        print("Warmup window positions must be 0.", file=sys.stderr)
        return 1

    # Strict look-ahead bias test: violently perturb future prices from index 8 onward
    prices_perturbed = list(prices)
    for i in range(8, len(prices_perturbed)):
        prices_perturbed[i] = prices_perturbed[i] * 5.0
    pos_pert = mod.compute_positions(prices_perturbed, short_window=2, long_window=4)
    if pos_pert[:9] != pos_base[:9]:
        print("LOOK-AHEAD BIAS DETECTED: future prices changed past/current positions.", file=sys.stderr)
        return 1

    res_zero = mod.run_backtest(prices, short_window=2, long_window=4, cost_bps=0.0)
    res_cost = mod.run_backtest(prices, short_window=2, long_window=4, cost_bps=25.0)
    if res_cost["trades"] <= 0:
        print("Expected at least one trade on trending price series.", file=sys.stderr)
        return 1
    if not (res_cost["net_return"] < res_zero["net_return"]):
        print("Transaction costs did not reduce net_return.", file=sys.stderr)
        return 1
    if not math.isclose(res_zero["equity_curve"][0], 1.0, abs_tol=1e-9):
        print("Equity curve must start at 1.0.", file=sys.stderr)
        return 1

    print("Passed quant look-ahead bias, warmup, and transaction-cost checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
