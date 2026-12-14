#!/usr/bin/env python3
"""Compare deterministic command hashes from x86_64 and ARM64 baseline artifacts."""
from __future__ import annotations
import json, sys
from pathlib import Path

def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def main() -> int:
    args = sys.argv[1:]
    allow_toolchain_mismatch = "--allow-toolchain-mismatch" in args
    args = [arg for arg in args if arg != "--allow-toolchain-mismatch"]
    if len(args) != 2:
        raise SystemExit("Usage: compare_native_parity.py [--allow-toolchain-mismatch] first.json second.json")
    x86, arm = load(args[0]), load(args[1])
    x86_machine, arm_machine = x86.get("host", {}).get("machine"), arm.get("host", {}).get("machine")
    if allow_toolchain_mismatch:
        if x86_machine not in {"arm64", "aarch64"} or arm_machine not in {"arm64", "aarch64"}:
            raise SystemExit(
                f"Apple/Linux ARM64 comparison requires two ARM64 artifacts, got "
                f"{x86_machine!r} and {arm_machine!r}"
            )
    else:
        if x86_machine not in {"x86_64", "AMD64"}:
            raise SystemExit(f"Expected x86_64 artifact, got machine={x86_machine!r}")
        if arm_machine not in {"arm64", "aarch64"}:
            raise SystemExit(f"Expected ARM64 artifact, got machine={arm_machine!r}")
    def index(report: dict) -> dict:
        return {(row["npcs"], row["mode"], row.get("scenario_energy", 60.0)): row["parity_hash"] for row in report.get("runs", [])}
    x86_runs, arm_runs = index(x86), index(arm)
    if not x86_runs or x86_runs.keys() != arm_runs.keys():
        raise SystemExit("Architecture artifacts have different or empty benchmark case sets.")
    for key in sorted(x86_runs):
        x_row = next(row for row in x86["runs"] if (row["npcs"], row["mode"], row.get("scenario_energy", 60.0)) == key)
        a_row = next(row for row in arm["runs"] if (row["npcs"], row["mode"], row.get("scenario_energy", 60.0)) == key)
        if x_row.get("compiler") != a_row.get("compiler") and not allow_toolchain_mismatch:
            raise SystemExit(
                f"Toolchain mismatch for npcs={key[0]} mode={key[1]} energy={key[2]}: "
                f"first={x_row.get('compiler')} second={a_row.get('compiler')}"
            )
    if allow_toolchain_mismatch:
        print("NOTE: toolchain mismatch explicitly allowed for cross-vendor architecture comparison.")
    mismatches = [(key, x86_runs[key], arm_runs[key]) for key in sorted(x86_runs) if x86_runs[key] != arm_runs[key]]
    if mismatches:
        for (npcs, mode, energy), x_hash, arm_hash in mismatches:
            x_row = next(row for row in x86["runs"] if (row["npcs"], row["mode"], row.get("scenario_energy", 60.0)) == (npcs, mode, energy))
            a_row = next(row for row in arm["runs"] if (row["npcs"], row["mode"], row.get("scenario_energy", 60.0)) == (npcs, mode, energy))
            print(f"PARITY MISMATCH npcs={npcs} energy={energy} mode={mode}: x86_64={x_hash} arm64={arm_hash}")
            print(f"  discrete: x86_64={x_row.get('discrete_parity_hash', 'not-recorded')} arm64={a_row.get('discrete_parity_hash', 'not-recorded')}")
            print(f"  floats:   x86_64={x_row.get('float_parity_hash', 'not-recorded')} arm64={a_row.get('float_parity_hash', 'not-recorded')}")
            for field in ("confidence_parity_hash", "stress_parity_hash", "uncertainty_parity_hash"):
                print(f"  {field}: x86_64={x_row.get(field, 'not-recorded')} arm64={a_row.get(field, 'not-recorded')}")
        raise SystemExit(1)
    print(f"PARITY PASS: {len(x86_runs)} cases produced identical command hashes on x86_64 ({x86_machine}) and ARM64 ({arm_machine}).")
    print("Timing fields were excluded from the hash by design.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
