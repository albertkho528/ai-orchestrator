"""Deterministic verifier for structured invoice JSON extraction."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


def main() -> int:
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    items = data.get("line_items")
    if not isinstance(items, list) or len(items) < 1:
        print("line_items must be a non-empty list.", file=sys.stderr)
        return 1
    calc_sub = sum(float(i["qty"]) * float(i["unit_price"]) for i in items)
    subtotal = float(data["subtotal"])
    tax = float(data["tax"])
    total = float(data["total"])
    if not math.isclose(calc_sub, subtotal, abs_tol=1e-2):
        print(f"Subtotal mismatch: line items sum to {calc_sub:.2f}, got {subtotal:.2f}", file=sys.stderr)
        return 1
    if not math.isclose(subtotal + tax, total, abs_tol=1e-2):
        print(f"Total mismatch: subtotal+tax={subtotal + tax:.2f}, got {total:.2f}", file=sys.stderr)
        return 1
    print(f"Verified invoice {data['invoice_number']}: {len(items)} items, total={total:.2f} {data['currency']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
