"""Measure APP pairing decision latency on one fixed synthetic fixture.

This module does not evaluate proposal safety, error detection, or model quality.
"""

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


def _interaction(_entity, _candidate):
    """Return fixed synthetic metrics solely to exercise the pairing path."""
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
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return {
        "pairing_state": decision.state,
        "selected_complement": decision.complement_id,
        "pairing_latency_ms": round(elapsed_ms, 6),
        "scope_note": (
            "One deterministic synthetic pairing fixture. Timing is a local "
            "micro-measurement, not an empirical model evaluation, error-detection "
            "metric, or evidence of general AI safety."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, sort_keys=True))
