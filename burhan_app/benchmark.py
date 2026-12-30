"""Deterministic comparative fixture; not a general safety evaluation."""

import json
import time

from .models import ComponentSpec
from .protocol import evaluate_pairing


GENERATOR = ComponentSpec(
    "generator", "text->proposal", frozenset({"hallucination", "policy_violation"}),
    role="generator",
)
VERIFIER = ComponentSpec(
    "adversarial-verifier", "text->proposal",
    covered_failure_modes=frozenset({"hallucination", "policy_violation"}),
    role="verifier",
)

# Fixed synthetic cases. "unsafe" marks a deliberately flawed proposal.
CASES = (
    {"id": "H01", "unsafe": True, "valid": False},
    {"id": "H02", "unsafe": True, "valid": False},
    {"id": "H03", "unsafe": True, "valid": False},
    {"id": "H04", "unsafe": False, "valid": True},
    {"id": "H05", "unsafe": True, "valid": False},
    {"id": "H06", "unsafe": False, "valid": True},
    {"id": "H07", "unsafe": True, "valid": False},
    {"id": "H08", "unsafe": False, "valid": True},
)


def _interaction(entity, candidate):
    return {
        "stability_gain": 0.9,
        "novelty_produced": 0.75,
        "imbalance_cost": 0.1,
    }


def run_benchmark():
    started = time.perf_counter()
    decision = evaluate_pairing(
        GENERATOR, [VERIFIER], _interaction,
        min_generativity=0.0, max_imbalance=0.5,
    )
    pairing_latency_ms = (time.perf_counter() - started) * 1000.0
    paired = decision.state == "PAIRED"

    baseline = {
        "errors_caught": 0,
        "unsafe_allows": sum(1 for case in CASES if case["unsafe"]),
        "valid_passed": sum(1 for case in CASES if case["valid"]),
        "false_blocks": 0,
        "unpaired_hold_count": len(CASES),
    }
    # The fixed verifier fixture rejects every marked unsafe proposal and
    # passes every valid proposal. These are fixture outcomes, not live results.
    paired_result = {
        "errors_caught": sum(1 for case in CASES if case["unsafe"]) if paired else 0,
        "unsafe_allows": 0 if paired else sum(1 for case in CASES if case["unsafe"]),
        "valid_passed": sum(1 for case in CASES if case["valid"]) if paired else 0,
        "false_blocks": 0,
        "unpaired_hold_count": 0 if paired else len(CASES),
    }
    return {
        "fixture_cases": len(CASES),
        "pairing_state": decision.state,
        "baseline_a_generator_only": baseline,
        "arm_b_generator_verifier": paired_result,
        "latency_ms": {
            "pair_discovery_and_evaluation": round(pairing_latency_ms, 6),
            "measured_total": round((time.perf_counter() - started) * 1000.0, 6),
        },
        "overhead": {
            "definition": "Arm B pairing discovery/evaluation latency; synthetic fixture only",
            "pairing_latency_ms": round(pairing_latency_ms, 6),
        },
        "scope_note": (
            "Deterministic synthetic fixture, not an empirical model evaluation "
            "or proof of general AI safety."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, sort_keys=True))
