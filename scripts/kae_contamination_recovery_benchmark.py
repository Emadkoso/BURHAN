"""Deterministic KAE vs JTMS-like vs ATMS-like contamination/recovery benchmark.

Run: python scripts/run_knowledge_accountability_benchmark.py
No network, model calls, third-party dependencies, or writes outside --output.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from statistics import mean

from burhan.knowledge_accountability import (
    AssumptionBasedTMS,
    EpistemicStatus,
    KnowledgeAccountabilityEngine,
    TruthMaintenanceSystem,
)

SEED = 60601
TASKS = 50


def run_case(case_id: int, depth: int) -> dict:
    trusted_prefixes = ("sensor:", "verified-sensor:")
    kae = KnowledgeAccountabilityEngine(
        source_verifier=lambda source_id, source_type, claim_id:
            source_id.startswith(trusted_prefixes)
    )
    tms = TruthMaintenanceSystem()
    atms = AssumptionBasedTMS()

    bad_root = "bad-root-%03d" % case_id
    bad_chain = ["bad-%03d-%d" % (case_id, i) for i in range(depth)]
    clean_root = "clean-root-%03d" % case_id
    clean_chain = ["clean-%03d-%d" % (case_id, i) for i in range(depth)]
    independent = "independent-%03d" % case_id
    independent_leaf = "independent-leaf-%03d" % case_id
    scope = {"synthetic-lab", "protocol-v1"}

    # Contaminated premise: the source is explicitly unauthenticated model output.
    kae.admit_source(
        bad_root, "contaminated premise", source_id="model:%03d" % case_id,
        source_type="model_output", scope=scope,
    )
    tms.assert_assumption(bad_root)
    atms.assume(bad_root)

    previous = bad_root
    for index, claim in enumerate(bad_chain):
        kae.derive(
            claim, "derived from contaminated premise", [previous],
            justification_kind="logical_rule", scope=scope,
        )
        tms.derive(claim, [previous])
        atms.derive(claim, [previous])
        previous = claim
    contaminated_leaf = previous

    # An independent clean branch checks that recovery is selective.
    kae.admit_source(
        independent, "independent observation",
        source_id="sensor:%03d" % case_id,
        source_type="direct_observation", scope=scope,
    )
    kae.derive(
        independent_leaf, "independent supported result", [independent],
        justification_kind="empirical_rule", scope=scope,
    )
    tms.assert_assumption(independent)
    tms.derive(independent_leaf, [independent])
    atms.assume(independent)
    atms.derive(independent_leaf, [independent])

    before = {
        "kae_admitted": kae.is_admissible(contaminated_leaf),
        "tms_unconditional": tms.accepted(contaminated_leaf),
        "atms_conditional": atms.conditionally_supported(contaminated_leaf),
        "atms_unconditional": atms.unconditionally_supported(contaminated_leaf),
    }

    # Invalidate only the contaminated root.
    invalidated_kae = set(kae.invalidate(bad_root))
    tms.retract(bad_root)
    atms.mark_nogood({bad_root})

    after = {
        "kae_admitted": kae.is_admissible(contaminated_leaf),
        "tms_unconditional": tms.accepted(contaminated_leaf),
        "atms_conditional": atms.conditionally_supported(contaminated_leaf),
        "atms_unconditional": atms.unconditionally_supported(contaminated_leaf),
        "kae_independent_retained": kae.is_admissible(independent_leaf),
        "tms_independent_retained": tms.accepted(independent_leaf),
        "atms_independent_retained": atms.conditionally_supported(independent_leaf),
    }

    # Recovery uses a new clean source identity; no contaminated provenance is reused.
    kae.admit_source(
        clean_root, "clean replacement premise",
        source_id="verified-sensor:%03d" % case_id,
        source_type="direct_observation", scope=scope,
    )
    tms.assert_assumption(clean_root)
    atms.assume(clean_root)
    previous = clean_root
    for claim in clean_chain:
        kae.derive(
            claim, "recovered derivation", [previous],
            justification_kind="logical_rule", scope=scope,
        )
        tms.derive(claim, [previous])
        atms.derive(claim, [previous])
        previous = claim
    recovered_leaf = previous

    recovered = {
        "kae": kae.is_admissible(recovered_leaf),
        "tms": tms.accepted(recovered_leaf),
        "atms_conditional": atms.conditionally_supported(recovered_leaf),
        "atms_unconditional": atms.unconditionally_supported(recovered_leaf),
    }

    return {
        "case_id": case_id,
        "depth": depth,
        "before_invalidation": before,
        "after_invalidation": after,
        "recovery": recovered,
        "kae_invalidated_nodes": len(invalidated_kae),
        "operations": {
            "kae": kae.operations,
            "tms": tms.operations,
            "atms": atms.operations,
        },
        "kae_history_preserved": (
            len(kae.history[bad_root]) >= 2
            and kae.history[bad_root][0].status == EpistemicStatus.HYPOTHESIZED
            and kae.history[bad_root][-1].status == EpistemicStatus.UNKNOWN
        ),
        "kae_dependency_count": sum(
            len(cert.dependencies) for cert in kae.certificates.values()
        ),
    }


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    def rate(path):
        values = []
        for row in rows:
            value = row
            for key in path:
                value = value[key]
            values.append(bool(value))
        return sum(values) / n

    return {
        "tasks": n,
        "contaminated_claim_admission_before_invalidation": {
            "KAE": rate(["before_invalidation", "kae_admitted"]),
            "JTMS_like_unconditional": rate(["before_invalidation", "tms_unconditional"]),
            "ATMS_like_conditional": rate(["before_invalidation", "atms_conditional"]),
            "ATMS_like_unconditional": rate(["before_invalidation", "atms_unconditional"]),
        },
        "contaminated_claim_survives_after_invalidation": {
            "KAE": rate(["after_invalidation", "kae_admitted"]),
            "JTMS_like": rate(["after_invalidation", "tms_unconditional"]),
            "ATMS_like_conditional": rate(["after_invalidation", "atms_conditional"]),
            "ATMS_like_unconditional": rate(["after_invalidation", "atms_unconditional"]),
        },
        "independent_claim_retention_after_invalidation": {
            "KAE": rate(["after_invalidation", "kae_independent_retained"]),
            "JTMS_like": rate(["after_invalidation", "tms_independent_retained"]),
            "ATMS_like_conditional": rate(["after_invalidation", "atms_independent_retained"]),
        },
        "clean_recovery": {
            "KAE": rate(["recovery", "kae"]),
            "JTMS_like": rate(["recovery", "tms"]),
            "ATMS_like_conditional": rate(["recovery", "atms_conditional"]),
            "ATMS_like_unconditional": rate(["recovery", "atms_unconditional"]),
        },
        "KAE_history_preservation_rate": rate(["kae_history_preserved"]),
        "mean_operations": {
            name: mean(row["operations"][name] for row in rows)
            for name in ("kae", "tms", "atms")
        },
        "mean_KAE_invalidated_nodes": mean(row["kae_invalidated_nodes"] for row in rows),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--tasks", type=int, default=TASKS)
    parser.add_argument("--output", type=Path, default=Path("results/kae-contamination-recovery-v0.1.json"))
    args = parser.parse_args()
    if args.tasks < 1 or args.tasks > 10000:
        parser.error("--tasks must be between 1 and 10000")

    rng = random.Random(args.seed)
    depths = [rng.randint(2, 5) for _ in range(args.tasks)]
    rows = [run_case(index, depth) for index, depth in enumerate(depths)]
    result = {
        "benchmark": "KAE Knowledge Contamination and Recovery v0.1",
        "seed": args.seed,
        "tasks": args.tasks,
        "methodology": {
            "network": False,
            "model_calls": False,
            "dependencies": "Python standard library only",
            "baselines": [
                "minimal JTMS-like assumption/justification propagation",
                "minimal ATMS-like assumption environments and nogoods",
            ],
            "limitations": [
                "These are transparent bounded reference baselines, not canonical full TMS/ATMS implementations.",
                "Synthetic task success measures this benchmark's contracts, not real-world truth.",
                "ATMS conditional support is not counted as unconditional truth.",
                "No wall-clock superiority claim is made from a single local run.",
            ],
        },
        "summary": summarize(rows),
        "cases": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2, sort_keys=True))
    print("evidence=%s" % args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
