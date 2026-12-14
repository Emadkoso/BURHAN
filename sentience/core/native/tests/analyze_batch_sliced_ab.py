#!/usr/bin/env python3
"""Aggregate same-runner sliced A/B results and enforce predeclared cost gates."""
import csv
import math
import statistics
import sys
from pathlib import Path

COST_LIMIT_PCT = 5.0
P99_WARNING_RATIO = 1.5
MAX_FAILURE_RATE_PCT = 0.1
BUDGET = "5000.000"
ORDERING_TICK_SCOPE = {
    "full": "A* heap only; consolidate/nth_element not triggered; serialization excluded",
    "cached": "A* heap + cache selection; consolidate/nth_element not triggered; serialization excluded",
}


def load(path, expected_fma, expected_ordering):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"FAIL: no benchmark rows in {path}")
    for row in rows:
        if row.get("compile_fma") != expected_fma:
            raise SystemExit(
                f"FAIL: {path} declares compile_fma={row.get('compile_fma')}, expected {expected_fma}"
            )
        if row.get("compile_ordering_fixes") != expected_ordering:
            raise SystemExit(
                f"FAIL: {path} declares compile_ordering_fixes={row.get('compile_ordering_fixes')}, "
                f"expected {expected_ordering}"
            )
        row["fma"] = expected_fma
        row["ordering_fixes"] = expected_ordering
    return rows


def median(values):
    return statistics.median(float(value) for value in values)


def main():
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: analyze_batch_sliced_ab.py FMA_ON_ORDER_ON.csv "
            "FMA_ON_ORDER_OFF.csv FMA_OFF_ORDER_ON.csv FMA_OFF_ORDER_OFF.csv"
        )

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
        raise SystemExit(
            f"FAIL: benchmark rows do not share one identified runner: {sorted(runner_names)}"
        )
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
        p99_brain = median([r["p99_brain_path_us_per_npc"] for r in group])
        threshold = median([r["derived_brain_path_threshold_us_per_npc"] for r in group])
        gap_ms = max(float(r["max_update_gap_at_60fps_ms"]) for r in group)
        failure_count = max(int(r["failure_npc_count"]) for r in group)
        failure_rate = max(float(r["failure_rate_pct"]) for r in group)
        fairness = "N/A"
        if budget == BUDGET:
            field = "fairness_gate_cached_5000us" if mode == "cached" else "fairness_gate_full_5000us"
            fairness_values = {r[field] for r in group}
            fairness = "PASS" if fairness_values == {"PASS"} and failure_rate <= MAX_FAILURE_RATE_PCT else "FAIL"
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
            "median_p99_brain_path_us_per_npc": f"{p99_brain:.6f}",
            "p99_measurement_method": "p99 across slices of elapsed_us/executed_NPCs; normalized proxy, not isolated per-NPC timing",
            "fma_off_p99_ratio_vs_on_order_on": "N/A",
            "derived_threshold_us_per_npc": f"{threshold:.6f}",
            "median_actual_to_threshold_ratio": f"{ratio:.6f}",
            "headroom_pct": f"{headroom:.3f}",
            "max_update_gap_at_60fps_ms": f"{gap_ms:.3f}",
            "max_failure_npc_count": failure_count,
            "max_failure_rate_pct": f"{failure_rate:.4f}",
            "failure_rate_limit_pct": f"{MAX_FAILURE_RATE_PCT:.4f}",
            "ordering_fixes_measured_tick_scope": ORDERING_TICK_SCOPE[mode],
            "fairness_gate": fairness,
            "high_per_npc_cost_ratio_gt_1_5": "YES" if ratio > 1.5 else "NO",
        })

    by_key = {
        (r["fma"], r["ordering_fixes"], r["mode"], r["budget_us"]): r
        for r in summary
    }
    failures = []
    for mode in ("full", "cached"):
        baseline_p99_for_csv = float(
            by_key[("on", "on", mode, BUDGET)]["median_p99_brain_path_us_per_npc"]
        )
        fma_off_p99_for_csv = float(
            by_key[("off", "on", mode, BUDGET)]["median_p99_brain_path_us_per_npc"]
        )
        p99_ratio_for_csv = (
            fma_off_p99_for_csv / baseline_p99_for_csv
            if baseline_p99_for_csv else math.inf
        )
        by_key[("off", "on", mode, BUDGET)][
            "fma_off_p99_ratio_vs_on_order_on"
        ] = f"{p99_ratio_for_csv:.6f}"
        # TU-level FMA-off cost: compare medians with ordering fixes enabled.
        baseline = float(by_key[("on", "on", mode, BUDGET)]["median_brain_path_us_per_npc"])
        fma_off = float(by_key[("off", "on", mode, BUDGET)]["median_brain_path_us_per_npc"])
        fma_cost = (fma_off / baseline - 1.0) * 100.0 if baseline else math.inf

        # This is A* heap cost in Full and A* + cache-selection cost in Cached.
        # consolidate/nth_element is not triggered by this workload; serialization is not in tick timing.
        # Fairness allows <=0.1% of NPCs to exceed the 200 ms per-NPC update-gap limit.
        no_order = float(by_key[("off", "off", mode, BUDGET)]["median_brain_path_us_per_npc"])
        ordering_cost = (fma_off / no_order - 1.0) * 100.0 if no_order else math.inf

        baseline_p99 = float(
            by_key[("on", "on", mode, BUDGET)]["median_p99_brain_path_us_per_npc"]
        )
        fma_off_p99 = float(
            by_key[("off", "on", mode, BUDGET)]["median_p99_brain_path_us_per_npc"]
        )
        p99_ratio = fma_off_p99 / baseline_p99 if baseline_p99 else math.inf

        print(
            f"{mode}: FMA_OFF_MEDIAN_COST={fma_cost:.3f}% (limit {COST_LIMIT_PCT:.1f}%), "
            f"ORDERING_FIXES_MEASURED_TICK_COST={ordering_cost:.3f}% "
            f"(scope: {ORDERING_TICK_SCOPE[mode]}), FMA_OFF_P99_RATIO={p99_ratio:.3f}"
        )
        if p99_ratio > P99_WARNING_RATIO:
            print(
                f"WARN: {mode} FMA-off p99 slice-normalized brain-path cost ratio "
                f"{p99_ratio:.3f} exceeds {P99_WARNING_RATIO:.1f}"
            )
        if fma_cost > COST_LIMIT_PCT:
            failures.append(
                f"{mode}: FMA-off median cost {fma_cost:.3f}% exceeds {COST_LIMIT_PCT:.1f}%"
            )
        if ordering_cost > COST_LIMIT_PCT:
            failures.append(
                f"{mode}: measured tick ordering cost {ordering_cost:.3f}% "
                f"exceeds {COST_LIMIT_PCT:.1f}%"
            )
        for ordering in ("on", "off"):
            row = by_key[("off", ordering, mode, BUDGET)]
            if row["fairness_gate"] != "PASS":
                failures.append(
                    f"{mode} ordering={ordering}: fairness gate FAIL "
                    f"(failure rate {row['max_failure_rate_pct']}%)"
                )

    out = Path("batch-sliced-ab-summary.csv")
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    print(f"Same runner verified: {runner_name}")
    print(f"Summary written: {out}")
    if failures:
        for failure in failures:
            print("FAIL:", failure, file=sys.stderr)
        raise SystemExit(1)
    print(
        "A/B ACCEPTANCE: PASS (both fairness modes pass; FMA-off and measured "
        "tick-ordering median costs <= 5.0%)."
    )


if __name__ == "__main__":
    main()
