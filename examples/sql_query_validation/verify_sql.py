"""Deterministic SQLite verifier for monthly net revenue cohort queries."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


def main() -> int:
    sql = Path(sys.argv[1]).read_text(encoding="utf-8").strip()
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL,
            gross_amount REAL NOT NULL,
            discount_amount REAL NOT NULL
        )
        """
    )
    cur.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
        [
            (1, "2026-01-05", "paid", 120.0, 20.0),
            (2, "2026-01-19", "paid", 80.5, 0.5),
            (3, "2026-01-25", "refunded", 500.0, 0.0),
            (4, "2026-02-02", "paid", 200.0, 15.25),
            (5, "2026-02-14", "refunded", 90.0, 10.0),
        ],
    )
    rows = cur.execute(sql).fetchall()
    expected = [
        ("2026-01", 2, 180.0),
        ("2026-02", 1, 184.75),
    ]
    if rows != expected:
        print(f"SQL mismatch: expected {expected}, got {rows}", file=sys.stderr)
        return 1
    print("Verified SQLite cohort query: 2 monthly cohorts matched exact counts and net revenue.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
