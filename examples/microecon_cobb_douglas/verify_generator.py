#!/usr/bin/env python3
"""Deterministic mathematical verifier for Cobb-Douglas question-bank generators."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("candidate_generator", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: verify_generator.py <candidate_module.py>", file=sys.stderr)
        return 2

    mod = load_module(Path(sys.argv[1]))
    for fn_name in ("generate_question", "grade_submission"):
        if not hasattr(mod, fn_name):
            print(f"Missing required function: {fn_name}", file=sys.stderr)
            return 1

    seen_prompts = set()
    for seed in range(1, 21):
        q = mod.generate_question(seed=seed, difficulty="standard")
        q_repeat = mod.generate_question(seed=seed, difficulty="standard")
        if q != q_repeat:
            print(f"Non-deterministic output for seed={seed}", file=sys.stderr)
            return 1

        for key in ("seed", "difficulty", "prompt", "parameters", "solution", "explanation"):
            if key not in q:
                print(f"Missing top-level key `{key}` for seed={seed}", file=sys.stderr)
                return 1

        p = q["parameters"]
        s = q["solution"]
        alpha, beta = float(p["alpha"]), float(p["beta"])
        px, py, income = float(p["px"]), float(p["py"]), float(p["income"])
        x_star, y_star, u_max = float(s["x_star"]), float(s["y_star"]), float(s["max_utility"])

        if not (alpha > 0 and beta > 0 and math.isclose(alpha + beta, 1.0, abs_tol=1e-9)):
            print(f"Invalid exponents alpha={alpha}, beta={beta}", file=sys.stderr)
            return 1
        if not (px > 0 and py > 0 and income > 0):
            print(f"Non-positive prices or income: {p}", file=sys.stderr)
            return 1

        expected_x = (alpha / (alpha + beta)) * (income / px)
        expected_y = (beta / (alpha + beta)) * (income / py)
        expected_u = (expected_x ** alpha) * (expected_y ** beta)

        if not math.isclose(x_star, expected_x, rel_tol=1e-5, abs_tol=1e-6):
            print(f"Wrong x_star for seed={seed}: got {x_star}, expected {expected_x}", file=sys.stderr)
            return 1
        if not math.isclose(y_star, expected_y, rel_tol=1e-5, abs_tol=1e-6):
            print(f"Wrong y_star for seed={seed}: got {y_star}, expected {expected_y}", file=sys.stderr)
            return 1
        if not math.isclose(px * x_star + py * y_star, income, rel_tol=1e-5, abs_tol=1e-6):
            print(f"Budget constraint violated for seed={seed}", file=sys.stderr)
            return 1
        if not math.isclose(u_max, expected_u, rel_tol=1e-4, abs_tol=1e-5):
            print(f"Wrong max_utility for seed={seed}: got {u_max}, expected {expected_u}", file=sys.stderr)
            return 1

        # Verify tangency condition: MRS = (alpha/beta) * (y_star / x_star) == px / py
        mrs = (alpha / beta) * (y_star / x_star)
        if not math.isclose(mrs, px / py, rel_tol=1e-5, abs_tol=1e-6):
            print(f"MRS != Px/Py for seed={seed}", file=sys.stderr)
            return 1

        seen_prompts.add(q["prompt"])

    if len(seen_prompts) < 10:
        print(f"Insufficient randomization: only {len(seen_prompts)} unique prompts in 20 seeds", file=sys.stderr)
        return 1

    # Verify grading & mistake classification on a non-symmetric alpha != beta case
    q_test = None
    for seed in range(1, 50):
        cand = mod.generate_question(seed=seed)
        if not math.isclose(cand["parameters"]["alpha"], cand["parameters"]["beta"], abs_tol=1e-3):
            q_test = cand
            break
    if q_test is None:
        print("Could not find asymmetric alpha != beta question in seeds 1..49", file=sys.stderr)
        return 1

    p = q_test["parameters"]
    s = q_test["solution"]

    g_ok = mod.grade_submission(q_test, s["x_star"], s["y_star"])
    if not g_ok.get("correct") or g_ok.get("mistake_type") != "none":
        print(f"Correct answer misgraded: {g_ok}", file=sys.stderr)
        return 1

    g_budget = mod.grade_submission(q_test, s["x_star"] * 2.0, s["y_star"] * 2.0)
    if g_budget.get("correct") or g_budget.get("mistake_type") != "budget_violation":
        print(f"Budget violation misclassified: {g_budget}", file=sys.stderr)
        return 1
    if int(g_budget.get("next_seed", q_test["seed"])) == int(q_test["seed"]):
        print("Wrong answer did not produce a new next_seed variation.", file=sys.stderr)
        return 1

    swapped_x = (p["beta"] * p["income"]) / p["px"]
    swapped_y = (p["alpha"] * p["income"]) / p["py"]
    g_swap = mod.grade_submission(q_test, swapped_x, swapped_y)
    if g_swap.get("correct") or g_swap.get("mistake_type") != "swapped_weights":
        print(f"Swapped weights misclassified: {g_swap}", file=sys.stderr)
        return 1

    print("Verified 20 deterministic Cobb-Douglas instances, MRS tangency, budget identity, and grading logic.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
