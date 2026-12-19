"""Deterministic hidden-polynomial benchmark for BURHAN Discovery Core."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from burhan.discovery import SymbolicLawDiscovery

def build_cases():
    linear = [{"x": i / 10.0, "y": 2.75 * (i / 10.0) - 4.0} for i in range(-60, 61)]
    quadratic = [{"x": i / 12.0, "y": 0.75 * (i / 12.0) ** 2 - 1.5 * (i / 12.0) + 2.0} for i in range(-60, 61)]
    interaction = []
    for i in range(-12, 13):
        for j in range(1, 14):
            x, z = i / 6.0, j / 5.0
            interaction.append({"x": x, "z": z, "y": 1.0 + 1.2 * x * z})
    return [("linear", linear, ["x"]), ("quadratic", quadratic, ["x"]), ("interaction", interaction, ["x", "z"])]

def run():
    engine = SymbolicLawDiscovery(max_degree=2, max_terms=4, min_test_r2=0.99)
    reports = []
    for name, rows, variables in build_cases():
        result = engine.discover(rows, "y", variables)
        reports.append({
            "case": name, "expression": result.expression,
            "train_mse": result.train_mse, "holdout_mse": result.test_mse,
            "holdout_r2": result.test_r2, "train_rows": result.train_rows,
            "holdout_rows": result.test_rows, "validated": result.validated,
        })
    return {
        "benchmark": "BURHAN Hidden Polynomial Laws v1",
        "method": "bounded polynomial basis; training-only BIC selection; deterministic holdout",
        "cases": reports, "all_validated": all(item["validated"] for item in reports),
        "limitations": ["synthetic deterministic data only", "polynomial basis up to degree two",
                        "holdout fit is not proof of causality or a scientific law"],
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if not report["all_validated"]:
        raise SystemExit(1)
