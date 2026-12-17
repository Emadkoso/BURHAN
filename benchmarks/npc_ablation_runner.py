#!/usr/bin/env python3
"""Run paired 60-seed NPC ablations without changing hardest_test.py."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import hardest_test as ht


def wilson(k, n, z=1.96):
    if not n:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    center = (p + z * z / (2 * n)) / d
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * (center - margin), 1), round(100 * (center + margin), 1)]


def run_role(role, label, seeds, max_nodes, output):
    classes = {
        "sentience": ht.SentiencePy,
        "plain": ht.PlainAStar,
        "trusting": ht.TrustingAStar,
    }
    cls = classes[role]
    rows = [ht.run(cls, seed, max_nodes) for seed in range(seeds)]
    successes = [bool(row["ok"]) for row in rows]
    summary = {
        "label": label,
        "role": role,
        "seeds": seeds,
        "max_nodes": max_nodes,
        "successes": sum(successes),
        "success_rate_pct": round(100 * sum(successes) / max(1, seeds), 1),
        "wilson_95_pct": wilson(sum(successes), seeds),
        "deaths": sum(bool(row["dead"]) for row in rows),
        "timeouts": sum(bool(row["timeout"]) for row in rows),
        "hazard_hits_mean": round(math.fsum(row["haz"] for row in rows) / max(1, seeds), 3),
        "mean_steps_on_success": round(
            math.fsum(row["steps"] for row, ok in zip(rows, successes) if ok) / max(1, sum(successes)), 2
        ),
        "per_seed_success": successes,
        "per_seed": rows,
        "hardest_test_sha256": hashlib.sha256(Path(__file__).with_name("hardest_test.py").read_bytes()).hexdigest(),
    }
    Path(output).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("per_seed", "per_seed_success")}, indent=2))


def aggregate(directory, output):
    root = Path(directory)
    labels = ["L1", "L2", "L3", "L4", "L5"]
    data = {label: json.loads((root / f"{label}.json").read_text(encoding="utf-8")) for label in labels}
    plain = json.loads((root / "PlainAStar.json").read_text(encoding="utf-8"))
    trusting = json.loads((root / "TrustingAStar.json").read_text(encoding="utf-8"))
    hashes = {item["hardest_test_sha256"] for item in [*data.values(), plain, trusting]}
    if len(hashes) != 1:
        raise SystemExit("ABORT: hardest_test.py hash differs across variants.")
    if any(item["seeds"] != 60 or item["max_nodes"] != 200 for item in [*data.values(), plain, trusting]):
        raise SystemExit("ABORT: inconsistent seed count or node budget.")
    report = {
        "protocol": "unchanged hardest_test.py; seeds 0..59; max_nodes=200",
        "hardest_test_sha256": next(iter(hashes)),
        "settings": {label: {k: v for k, v in item.items() if k not in ("per_seed", "per_seed_success")} for label, item in data.items()},
        "baselines": {
            "PlainAStar": {k: v for k, v in plain.items() if k not in ("per_seed", "per_seed_success")},
            "TrustingAStar": {k: v for k, v in trusting.items() if k not in ("per_seed", "per_seed_success")},
        },
        "paired_exact_sign_tests": {},
        "adjacent_layer_deltas": {},
    }
    for label, item in data.items():
        for baseline_name, baseline in (("PlainAStar", plain), ("TrustingAStar", trusting)):
            w, l, p = ht.sign_test(item["per_seed_success"], baseline["per_seed_success"])
            report["paired_exact_sign_tests"][f"{label}_vs_{baseline_name}"] = {
                "wins": w, "losses": l, "p": p
            }
    for left, right in zip(labels, labels[1:]):
        a, b = data[left]["per_seed_success"], data[right]["per_seed_success"]
        w, l, p = ht.sign_test(b, a)
        report["adjacent_layer_deltas"][f"{right}_vs_{left}"] = {
            "success_delta": data[right]["successes"] - data[left]["successes"],
            "wins": w, "losses": l, "p": p,
        }
    Path(output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("sentience", "plain", "trusting"))
    parser.add_argument("--label")
    parser.add_argument("--seeds", type=int, default=60)
    parser.add_argument("--max-nodes", type=int, default=200)
    parser.add_argument("--output")
    parser.add_argument("--aggregate-dir")
    args = parser.parse_args()
    if args.aggregate_dir:
        if not args.output:
            parser.error("--output is required with --aggregate-dir")
        aggregate(args.aggregate_dir, args.output)
        return
    if not all((args.role, args.label, args.output)):
        parser.error("--role, --label and --output are required for a run")
    run_role(args.role, args.label, args.seeds, args.max_nodes, args.output)


if __name__ == "__main__":
    main()
