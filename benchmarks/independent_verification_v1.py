"""Deterministic KAE conformance and scalability probe.

This is an offline engineering benchmark, not an external certification or a
comparison against commercial products. Expected states are declared by the
fixture author and checked independently of KAE's returned state.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import time
from typing import Any, Dict, List, Optional

from burhan.kae_evidence_kernel import (
    EpistemicState,
    KnowledgeAccountabilityKernel,
    Polarity,
)


def _scenario(name: str) -> Dict[str, Any]:
    kernel = KnowledgeAccountabilityKernel()
    claim = "claim:" + name
    expected = EpistemicState.UNKNOWN
    scope = ["environment:test"]

    if name == "empty":
        pass
    elif name == "unauthenticated":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=False,
            content_verified=True, scope=scope,
        )
    elif name == "unverified_content":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=False, scope=scope,
        )
    elif name == "supported":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=True, scope=scope,
        )
        expected = EpistemicState.SUPPORTED
    elif name == "conflict":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=True, scope=scope,
        )
        kernel.add_evidence(
            "e2", claim, "source-b", polarity=Polarity.REFUTE,
            source_authenticated=True, content_verified=True, scope=scope,
        )
        expected = EpistemicState.CONFLICT
    elif name == "revoked_evidence":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=True, scope=scope,
        )
        kernel.revoke_evidence("e1", reason="fixture revocation")
    elif name == "revoked_source":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=True, scope=scope,
        )
        kernel.revoke_source("source-a", reason="fixture source revocation")
    elif name == "scope_mismatch":
        kernel.add_evidence(
            "e1", claim, "source-a", source_authenticated=True,
            content_verified=True, scope=["environment:room-a"],
        )
        scope = ["environment:room-b"]
    elif name == "revoked_ancestor":
        kernel.add_evidence(
            "root", claim, "source-root", source_authenticated=True,
            content_verified=True, scope=scope,
        )
        kernel.add_evidence(
            "derived", claim, "derived-source", source_authenticated=True,
            content_verified=True, scope=scope, derived_from=["root"],
        )
        kernel.revoke_evidence("root", reason="fixture ancestor revocation")
    else:
        raise ValueError("unknown scenario: " + name)

    return {
        "name": name,
        "kernel": kernel,
        "claim_id": claim,
        "scope": scope,
        "expected": expected,
    }


SCENARIO_NAMES = (
    "empty",
    "unauthenticated",
    "unverified_content",
    "supported",
    "conflict",
    "revoked_evidence",
    "revoked_source",
    "scope_mismatch",
    "revoked_ancestor",
)


def run_conformance() -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for name in SCENARIO_NAMES:
        fixture = _scenario(name)
        kernel = fixture["kernel"]
        observed = kernel.state(fixture["claim_id"], scope=fixture["scope"])
        encoded = kernel.to_json()
        restored = KnowledgeAccountabilityKernel.from_json(encoded)
        restored_state = restored.state(
            fixture["claim_id"], scope=fixture["scope"]
        )
        ledger_valid = kernel.verify_ledger() and restored.verify_ledger()
        rows.append({
            "scenario": name,
            "expected": fixture["expected"].value,
            "observed": observed.value,
            "restored": restored_state.value,
            "ledger_valid": ledger_valid,
            "pass": (
                observed is fixture["expected"]
                and restored_state is fixture["expected"]
                and ledger_valid
            ),
        })

    return {
        "scenario_count": len(rows),
        "passed": sum(1 for row in rows if row["pass"]),
        "failed": sum(1 for row in rows if not row["pass"]),
        "rows": rows,
    }


def run_scalability(sizes: List[int]) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError("all scalability sizes must be positive integers")
        kernel = KnowledgeAccountabilityKernel(max_paths=max(10_000, size + 1))
        started = time.perf_counter()
        for index in range(size):
            kernel.add_evidence(
                "evidence-%d" % index,
                "claim-%d" % index,
                "source-%d" % index,
                source_authenticated=True,
                content_verified=True,
                scope=["benchmark:global"],
            )
        append_ms = (time.perf_counter() - started) * 1000.0

        encoded = kernel.to_json()
        started = time.perf_counter()
        restored = KnowledgeAccountabilityKernel.from_json(
            encoded, max_paths=max(10_000, size + 1)
        )
        restore_ms = (time.perf_counter() - started) * 1000.0
        results.append({
            "events": size,
            "append_total_ms": round(append_ms, 3),
            "append_ms_per_event": round(append_ms / size, 6),
            "restore_ms": round(restore_ms, 3),
            "serialized_bytes": len(encoded.encode("utf-8")),
            "restored_events": len(restored.events),
            "ledger_valid": restored.verify_ledger(),
        })
    return results


def run_suite(sizes: Optional[List[int]] = None) -> Dict[str, Any]:
    conformance = run_conformance()
    scalability = run_scalability(sizes or [10, 50, 100, 250, 500, 1000])
    return {
        "benchmark": "burhan_independent_verification_scalability_v1",
        "protocol_version": 1,
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "commit_sha": os.environ.get("GITHUB_SHA"),
        },
        "design": {
            "network_calls": 0,
            "model_calls": 0,
            "paid_api_calls": 0,
            "randomness": "none",
            "expected_states": "predeclared deterministic fixtures",
            "scope": "KAE conformance and ledger serialization/restore scaling",
        },
        "conformance": conformance,
        "scalability": scalability,
        "limitations": [
            "This is not an independent third-party audit.",
            "The deterministic fixture oracle is authored alongside this harness.",
            "The verifier booleans are test inputs, not proof of real-world source authenticity.",
            "Timing results are environment-specific and have no pass/fail latency threshold.",
            "The benchmark does not measure LLM reasoning, semantic accuracy, or production security.",
        ],
        "overall_pass": (
            conformance["failed"] == 0
            and all(item["ledger_valid"] for item in scalability)
            and all(item["restored_events"] == item["events"] for item in scalability)
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="independent-verification-v1.json")
    parser.add_argument(
        "--sizes", default="10,50,100,250",
        help="comma-separated positive event counts for the scalability probe",
    )
    args = parser.parse_args()
    sizes = [int(value.strip()) for value in args.sizes.split(",") if value.strip()]
    report = run_suite(sizes)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
