#!/usr/bin/env python3
"""Aggregate same-runner sliced A/B results and enforce predeclared cost gates."""
import csv
import math
import statistics
import sys
from pathlib import Path

COST_LIMIT_PCT = 5.0
BUDGET = "5000.000"


def load(path, fma, ordering):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"FAIL: no benchmark rows in {path}")
    for row in rows:
        row["fma"] = fma
        row["ordering_fixes"] = ordering
    return rows


def median(values):
    return statistics.median(float(value) for value in values)


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: analyze_batch_sliced_ab.py FMA_ON_ORDER_ON.csv FMA_ON_ORDER_OFF.csv FMA_OFF_ORDER_ON.csv FMA_OFF_ORDER_OFF.csv")

    configs = [
        ("on", "on", sys.argv[1]),
        ("on", "off", sys.argv[2]),
        ("off", "on", sys.argv[3]),
        ("off", "off", sys.argv[4]),
    ]
    rows = []
    for fma, ordering, path in configs:
        rows.extend(load(path, fma, ordering))

    runner_names = {row["runner_name"] for row in rows}
    if len(runner_names) != 1 or "unknown" in runner_names:
        raise SystemExit(f"FAIL: benchmark rows do not share one identified runner: {sorted(runner_names)}")
    runner_name = next(iter(runner_names))

    groups = {}
    for row in rows:
        key = (row["fma"], row["ordering_fixes"], row["mode"], row["budget_us"])
        groups.setdefault(key, []).append(row)
    for key, group in groups.items():
        if len(group) != 3:
            raise SystemExit(f"FAIL: expected exactly 3 repetitions for {key}, found {len(group)}")

    summary = []
    for key, group in sorted(groups.items()):
        fma, ordering, mode, budget = key
        brain = median([r["brain_path_us_per_npc"] for r in group])
        threshold = median([r["derived_brain_path_threshold_us_per_npc"] for r in group])
        gap_ms = max(float(r["max_update_gap_at_60fps_ms"]) for r in group)
        fairness = "N/A"
        if budget == BUDGET:
            field = "fairness_gate_cached_5000us" if mode == "cached" else "fairness_gate_full_5000us"
            fairness_values = {r[field] for r in group}
            fairness = "PASS" if fairness_values == {"PASS"} else "FAIL"
        ratio = brain / threshold if threshold else math.inf
        headroom = (threshold - brain) * 100.0 / threshold if threshold else -math.inf
        summary.append({
            "runner_name": runner_name,
            "fma": fma,
            "ordering_fixes": ordering,
            "mode": mode,
            "budget_us": budget,
            "repetitions": len(group),
            "median_brain_path_us_per_npc": f"{brain:.6f}",
            "derived_threshold_us_per_npc": f"{threshold:.6f}",
            "median_actual_to_threshold_ratio": f"{ratio:.6f}",
            "headroom_pct": f"{headroom:.3f}",
            "max_update_gap_at_60fps_ms": f"{gap_ms:.3f}",
            "fairness_gate": fairness,
            "high_per_npc_cost_ratio_gt_1_5": "YES" if ratio > 1.5 else "NO",
        })

    out = Path("batch-sliced-ab-summary.csv")
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    by_key = {(r["fma"], r["ordering_fixes"], r["mode"], r["budget_us"]): r
              for r in summary}
    failures = []
    for mode in ("full", "cached"):
        # TU-level FMA-off cost: FMA off vs on with ordering fixes enabled.
        baseline = float(by_key[("on", "on", mode, BUDGET)]["median_brain_path_us_per_npc"])
        fma_off = float(by_key[("off", "on", mode, BUDGET)]["median_brain_path_us_per_npc"])
        fma_cost = (fma_off / baseline - 1.0) * 100.0 if baseline else math.inf
        # Runtime ordering-fix cost at FMA off; serialization canonicalization is
        # part of this factor but is not exercised by the per-tick timing path.
        no_order = float(by_key[("off", "off", mode, BUDGET)]["median_brain_path_us_per_npc"])
        ordering_cost = (fma_off / no_order - 1.0) * 100.0 if no_order else math.inf
        print(f"{mode}: FMA_OFF_COST={fma_cost:.3f}% (limit {COST_LIMIT_PCT:.1f}%), "
              f"ORDERING_FIXES_TICK_COST={ordering_cost:.3f}% (limit {COST_LIMIT_PCT:.1f}%)")
        if fma_cost > COST_LIMIT_PCT:
            failures.append(f"{mode}: FMA-off cost {fma_cost:.3f}% exceeds {COST_LIMIT_PCT:.1f}%")
        if ordering_cost > COST_LIMIT_PCT:
            failures.append(f"{mode}: ordering-fixes tick cost {ordering_cost:.3f}% exceeds {COST_LIMIT_PCT:.1f}%")
        for ordering in ("on", "off"):
            fairness = by_key[("off", ordering, mode, BUDGET)]["fairness_gate"]
            if fairness != "PASS":
                failures.append(f"{mode} ordering={ordering}: fairness gate is {fairness}")

    print(f"Same runner verified: {runner_name}")
    print(f"Summary written: {out}")
    if failures:
        for failure in failures:
            print("FAIL:", failure, file=sys.stderr)
        raise SystemExit(1)
    print("A/B ACCEPTANCE: PASS (both fairness modes pass; FMA-off and runtime ordering-fix costs <= 5.0%)")


if __name__ == "__main__":
    main()
