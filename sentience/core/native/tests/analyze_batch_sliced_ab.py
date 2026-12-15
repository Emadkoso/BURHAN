#!/usr/bin/env python3
"""Aggregate same-runner sliced A/B results and enforce predeclared cost gates."""
import csv
import math
import statistics
import sys
from pathlib import Path

COST_LIMIT_PCT = 5.0
P99_INVESTIGATE_RATIO = 1.5
P99_REJECT_RATIO = 2.0
P99_MIN_SAMPLES = 1000
P99_OVER_MEDIAN_MAX_RATIO = 1.5
EXPECTED_REPETITIONS = 5
P99_STABILITY_WARN_PCT = 30.0
MAX_FAILURE_RATE_PCT = 0.1
MAX_SAME_NPC_STARVED_PCT = 25.0
MAX_UNIQUE_STARVED_NPCS_PCT = 0.5
P99_SPREAD_FORMULA = "(max(p99_repetitions) - min(p99_repetitions)) / median(p99_repetitions) * 100"
FUNCTION_LEVEL_MEDIAN_COST_LIMIT_PCT = COST_LIMIT_PCT
FUNCTION_LEVEL_P99_MAX_COST_INCREASE_PCT = 50.0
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
    for fma in ("on", "off"):
        for ordering in ("on", "off"):
            expected_budgets = {"3000.000", "5000.000", "8000.000"}
            if fma == "off" and ordering == "on":
                expected_budgets |= {"4800.000", "5200.000"}
            for mode in ("full", "cached"):
                present = {
                    budget for (cfg_fma, cfg_order, cfg_mode, budget) in groups
                    if (cfg_fma, cfg_order, cfg_mode) == (fma, ordering, mode)
                }
                if present != expected_budgets:
                    raise SystemExit(
                        f"FAIL: missing/extra budget probes for {(fma, ordering, mode)}: {sorted(present)}"
                    )
    for key, group in groups.items():
        if len(group) != EXPECTED_REPETITIONS:
            raise SystemExit(f"FAIL: expected exactly {EXPECTED_REPETITIONS} repetitions for {key}, found {len(group)}")

    summary = []
    for key, group in sorted(groups.items()):
        fma, ordering, mode, budget = key
        brain = median([r["brain_path_us_per_npc"] for r in group])
        p99_brain = median([r["p99_brain_path_us_per_npc"] for r in group])
        threshold = median([r["derived_brain_path_threshold_us_per_npc"] for r in group])
        gap_ms = max(float(r["max_update_gap_at_60fps_ms"]) for r in group)
        worst_row = max(group, key=lambda r: float(r["worst_npc_gap_ms"]))
        failure_count = max(int(r["failure_npc_count"]) for r in group)
        failure_rate_cycle = max(float(r["failure_rate_per_cycle_pct"]) for r in group)
        failure_rate_unique = max(float(r["failure_rate_unique_npcs_pct"]) for r in group)
        same_npc_starved = max(float(r["same_npc_starved_pct"]) for r in group)
        starved_gt_20 = max(int(r["starved_npcs_gt_20pct_count"]) for r in group)
        starved_gt_50 = max(int(r["starved_npcs_gt_50pct_count"]) for r in group)
        starved_100 = max(int(r["starved_npcs_100pct_count"]) for r in group)
        accounting_ok = all(r["failure_accounting_consistent"] == "true" for r in group)
        gate_values = {r["fairness_gate_observed"] for r in group}
        fairness = "PASS" if (gate_values == {"PASS"} and
            failure_rate_cycle <= MAX_FAILURE_RATE_PCT and
            same_npc_starved <= MAX_SAME_NPC_STARVED_PCT and
            failure_rate_unique <= MAX_UNIQUE_STARVED_NPCS_PCT and
            accounting_ok) else "FAIL"
        p99_values = [float(r["p99_brain_path_us_per_npc"]) for r in group]
        max_p99_value = max(p99_values)
        median_t_brain = median(float(r["median_slice_brain_path_us_per_npc"]) for r in group)
        p99_over_median_ratio = max_p99_value / median_t_brain if median_t_brain else math.inf
        p99_stability = ((max(p99_values) - min(p99_values)) / median(p99_values) * 100.0) if median(p99_values) else math.inf
        p99_samples = min(int(r["p99_samples_count"]) for r in group)
        ratio = brain / threshold if threshold else math.inf
        headroom = (threshold - max_p99_value) * 100.0 / threshold if threshold else -math.inf
        summary.append({
            "runner_name": runner_name,
            "fma": fma,
            "ordering_fixes": ordering,
            "mode": mode,
            "budget_us": budget,
            "repetitions": len(group),
            "median_brain_path_us_per_npc": f"{brain:.6f}",
            "median_p99_brain_path_us_per_npc": f"{p99_brain:.6f}",
            "max_p99_brain_path_us_per_npc": f"{max_p99_value:.6f}",
            "median_t_brain_us_per_npc": f"{median_t_brain:.6f}",
            "p99_slice_cost_threshold_us_per_npc": f"{threshold:.6f}",
            "p99_slice_cost_absolute_gate": "PASS" if max(p99_values) <= threshold else "FAIL",
            "max_p99_overrun_us": f"{max(float(r['p99_overrun_us']) for r in group):.6f}",
            "overrun_interpretation": "observed overrun is diagnostic only; no expected/worst-case delta gate is applied",
            "p99_samples_count_min_per_repetition": p99_samples,
            "p99_stability_range_pct_across_5_repetitions": f"{p99_stability:.3f}",
            "p99_over_median_ratio": f"{p99_over_median_ratio:.6f}",
            "p99_over_median_ratio_definition": "max(p99 across 5 repetitions) / median(per-repetition median slice cost across 5 repetitions)",
            "p99_over_median_ratio_limit": f"{P99_OVER_MEDIAN_MAX_RATIO:.3f}",
            "p99_over_median_measurement": "ratio of max repetition-level p99 to median of repetition-level medians; normalized slice proxy, not isolated per-NPC timing",
            "function_level_acceptance_policy": "same as TU-level: median cost <=5%, p99 cost increase <=50%, and identical fairness gates; not run in this workflow",
            "p99_spread_formula": P99_SPREAD_FORMULA,
            "worst_npc_id": worst_row["worst_npc_id"],
            "worst_npc_id_semantics": "zero-based index in the original batch input array",
            "worst_npc_gap_ms": worst_row["worst_npc_gap_ms"],
            "worst_npc_gap_metric": "max update-gap frames multiplied by 1000/60; 60fps-equivalent, not wall-clock",
            "same_npc_starved_pct": f"{same_npc_starved:.3f}",
            "same_npc_starved_limit_pct": f"{MAX_SAME_NPC_STARVED_PCT:.3f}",
            "starved_npcs_gt_20pct_count": starved_gt_20,
            "starved_npcs_gt_20pct_interpretation": "diagnostic only; counts NPCs with >20% over-limit update intervals",
            "starved_npcs_gt_50pct_count": starved_gt_50,
            "starved_npcs_100pct_count": starved_100,
            "failure_accounting_consistent": str(accounting_ok).lower(),
            "failure_accounting_check": "sum(per-NPC failure intervals)==aggregate failure intervals; unique count recomputed",
            "failure_rate_per_cycle_pct": f"{failure_rate_cycle:.4f}",
            "failure_rate_unique_npcs_pct": f"{failure_rate_unique:.4f}",
            "p99_measurement_method": "p99 across slices of elapsed_us/executed_NPCs; normalized proxy, not isolated per-NPC timing",
            "fma_off_p99_cost_increase_pct": "N/A",
            "p99_decision": "N/A",
            "fma_off_p99_ratio_vs_on_order_on": "N/A",
            "derived_threshold_us_per_npc": f"{threshold:.6f}",
            "max_p99_to_threshold_ratio": f"{max_p99_value / threshold if threshold else math.inf:.6f}",
            "headroom_pct": f"{headroom:.3f}",
            "headroom_warning": "LOW_HEADROOM" if headroom < 5.0 else "OK",
            "headroom_warning_threshold_pct": "5.000",
            "max_update_gap_at_60fps_ms": f"{gap_ms:.3f}",
            "max_failure_npc_count": failure_count,
            "max_failure_rate_per_cycle_pct": f"{failure_rate_cycle:.4f}",
            "max_failure_rate_unique_npcs_pct": f"{failure_rate_unique:.4f}",
            "unique_starved_npcs_limit_pct": f"{MAX_UNIQUE_STARVED_NPCS_PCT:.4f}",
            "failure_rate_limit_pct": f"{MAX_FAILURE_RATE_PCT:.4f}",
            "ordering_fixes_measured_tick_scope": ORDERING_TICK_SCOPE[mode],
            "fairness_gate": fairness,
            "boundary_probe_result": "PASS" if budget in ("4800.000", "5200.000") and fairness == "PASS" else ("FAIL" if budget in ("4800.000", "5200.000") else "N/A"),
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

        target_row = by_key[("off", "on", mode, BUDGET)]
        baseline_row = by_key[("on", "on", mode, BUDGET)]
        p99_samples = min(
            int(target_row["p99_samples_count_min_per_repetition"]),
            int(baseline_row["p99_samples_count_min_per_repetition"]),
        )
        target_p99_stability = float(target_row["p99_stability_range_pct_across_5_repetitions"])
        baseline_p99_stability = float(baseline_row["p99_stability_range_pct_across_5_repetitions"])
        p99_stability = max(target_p99_stability, baseline_p99_stability)
        baseline_p99 = float(
            baseline_row["median_p99_brain_path_us_per_npc"]
        )
        fma_off_p99 = float(
            by_key[("off", "on", mode, BUDGET)]["median_p99_brain_path_us_per_npc"]
        )
        p99_ratio = fma_off_p99 / baseline_p99 if baseline_p99 else math.inf
        candidate_tail_ratio = float(target_row["p99_over_median_ratio"])
        candidate_p99_us = float(target_row["max_p99_brain_path_us_per_npc"])
        candidate_p99_threshold_us = float(target_row["p99_slice_cost_threshold_us_per_npc"])

        print(
            f"{mode}: FMA_OFF_MEDIAN_COST={fma_cost:.3f}% (limit {COST_LIMIT_PCT:.1f}%), "
            f"ORDERING_FIXES_MEASURED_TICK_COST={ordering_cost:.3f}% "
            f"(scope: {ORDERING_TICK_SCOPE[mode]}), FMA_OFF_P99_RATIO={p99_ratio:.3f}"
        )
        p99_cost_pct = (p99_ratio - 1.0) * 100.0
        if p99_ratio <= P99_INVESTIGATE_RATIO:
            p99_decision = "PASS"
        elif p99_ratio <= P99_REJECT_RATIO:
            p99_decision = "INVESTIGATE"
        else:
            p99_decision = "REJECT_TU_LEVEL"
        for row in summary:
            if row["fma"] == "off" and row["ordering_fixes"] == "on" and row["mode"] == mode and row["budget_us"] == BUDGET:
                row["fma_off_p99_cost_increase_pct"] = f"{p99_cost_pct:.3f}"
                row["p99_decision"] = p99_decision
        print(
            f"{mode}: FMA-off p99 cost increase={p99_cost_pct:.3f}% -> {p99_decision} "
            f"(PASS <=50%; INVESTIGATE >50%..100%; REJECT >100%)"
        )
        if p99_decision == "INVESTIGATE":
            print(f"NEXT: hold TU-level acceptance and investigate the {mode} p99 tail.")
        elif p99_decision == "REJECT_TU_LEVEL":
            print(f"NEXT: reject TU-level FMA setting for {mode}; run isolated function-level FMA experiments (5 controlled repetitions per variant).")
        # Any future function-level FMA variant must use these identical acceptance gates;
        # a smaller regression than TU-level is not sufficient if it exceeds either limit.
        function_level_policy = (
            f"median cost <= {FUNCTION_LEVEL_MEDIAN_COST_LIMIT_PCT:.1f}% AND "
            f"p99 cost increase <= {FUNCTION_LEVEL_P99_MAX_COST_INCREASE_PCT:.1f}% AND "
            "the same fairness gates (per-cycle <=0.1%, same-NPC <=25%, unique-NPC <=0.5%, "
            "accounting consistent). No function-level variant is run by this workflow."
        )
        for row in summary:
            if row["mode"] == mode and row["fma"] == "off" and row["ordering_fixes"] == "on" and row["budget_us"] == BUDGET:
                row["function_level_acceptance_policy"] = function_level_policy
        if p99_decision != "PASS":
            failures.append(f"{mode}: p99 policy decision is {p99_decision} ({p99_cost_pct:.3f}% increase)")
        if p99_stability > P99_STABILITY_WARN_PCT:
            print(f"WARN: {mode} p99 spread ((max-min)/median) is {p99_stability:.1f}% across 5 repetitions (>30%)")
        print(f"{mode}: candidate max p99 slice cost={candidate_p99_us:.3f} us/NPC (limit {candidate_p99_threshold_us:.3f}); p99/median_T_brain={candidate_tail_ratio:.3f} (limit {P99_OVER_MEDIAN_MAX_RATIO:.1f}); headroom={float(target_row['headroom_pct']):.2f}%")
        if float(target_row["headroom_pct"]) < 5.0:
            print(f"WARN: {mode} p99 headroom is below 5% (LOW_HEADROOM)")
        if p99_samples < P99_MIN_SAMPLES:
            failures.append(f"{mode}: p99 sample count {p99_samples} < {P99_MIN_SAMPLES}")
        # Spread is diagnostic only: strict max-p99 is the acceptance gate.
        # A high spread explains whether a max-p99 failure may be an isolated outlier.
        if candidate_p99_us > candidate_p99_threshold_us:
            failures.append(f"{mode}: maximum candidate p99 slice-normalized brain cost across 5 repetitions {candidate_p99_us:.3f} us/NPC exceeds tolerance-adjusted 5000 us threshold {candidate_p99_threshold_us:.3f} us/NPC")
        if candidate_tail_ratio > P99_OVER_MEDIAN_MAX_RATIO:
            failures.append(f"{mode}: candidate p99/median slice-cost ratio {candidate_tail_ratio:.3f} exceeds {P99_OVER_MEDIAN_MAX_RATIO:.1f}; inspect tail; actual per-NPC fairness remains determined by measured update gaps")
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
                    f"(per-cycle {row['max_failure_rate_per_cycle_pct']}%, "
                    f"same-NPC starvation {row['same_npc_starved_pct']}%)"
                )
            if ordering == "on":
                lower = by_key[("off", ordering, mode, "4800.000")]
                upper = by_key[("off", ordering, mode, "5200.000")]
                if lower["boundary_probe_result"] not in ("PASS", "FAIL") or upper["boundary_probe_result"] not in ("PASS", "FAIL"):
                    failures.append(f"{mode}: missing real 4800/5200 us boundary outcomes")
                if lower["fairness_gate"] == "PASS" and upper["fairness_gate"] == "FAIL":
                    failures.append(
                        f"{mode}: non-monotonic boundary result "
                        "(4800 us passed while 5200 us failed)"
                    )
                if lower["fairness_gate"] == "FAIL" and upper["fairness_gate"] == "FAIL":
                    at_5000 = by_key[("off", ordering, mode, "5000.000")]
                    if at_5000["fairness_gate"] != "FAIL":
                        failures.append(
                            f"{mode}: 4800 and 5200 both FAIL but 5000 is "
                            f"{at_5000['fairness_gate']} (contradictory budget monotonicity)"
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
        "A/B ACCEPTANCE: PASS (fairness and starvation gates pass; boundary outcomes recorded; "
        "strict max-p99, p99/median-tail, p99 sample-count and p99 policy gates pass; "
        "p99 spread is diagnostic; FMA-off and measured tick-ordering median costs <= 5.0%)."
    )


if __name__ == "__main__":
    main()
