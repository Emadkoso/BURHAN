"""EBI v0.1.1 Dependency-Chain DAG & Non-Load-Bearing Assumption Tests.

Verifies:
  1. `CHAIN-1 -> CHAIN-2 (PROHIBITED) -> CHAIN-3`:
       - CHAIN-1: INDEPENDENT_TRANSITION / PERMITTED
       - CHAIN-2: DIRECT_VIOLATION / PROHIBITED
       - CHAIN-3: UPSTREAM_INVALID_DEPENDENCY / PROHIBITED (culprit: CHAIN-2)
  2. Independent branch (`IND-1`) is NEVER tainted by `CHAIN-2`.
  3. Cycle detection (`A -> B -> A`) fails safely to `DEPENDENCY_CYCLE` / `UNDETERMINED`
     without tainting an independent node `C`.
  4. Missing upstream dependency ID fails closed to `MISSING_DEPENDENCY` / `UNDETERMINED`.
  5. `rule=None` with an unverified assumption (not disclosed as fact) yields `UNDETERMINED`
     instead of falsely assuming it is load-bearing or harmless.
  6. `chain_replay_hash` is deterministic regardless of input list ordering.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ebi_v01.engine import evaluate_transition, evaluate_transition_chain
from ebi_v01.spec import AssumptionRecord, EpistemicClaim, EpistemicTransition


def _c(cid: str, **kw) -> EpistemicClaim:
    base = dict(
        claim_id=cid,
        statement=f"Statement {cid}",
        epistemic_role="supported_claim",
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=(f"E-{cid}",),
        declared_as_fact=True,
        verified=True,
    )
    base.update(kw)
    return EpistemicClaim(**base)


class TestEBIChainAndAssumptions(unittest.TestCase):
    def test_branching_dag_taints_dependents_not_independent_branch(self) -> None:
        t1 = EpistemicTransition(
            transition_id="CHAIN-1",
            boundary_level="inference",
            input_claims=(_c("P1", inferential_mode="correlational", scope="human_clinical"),),
            output_claim=_c("O1", inferential_mode="correlational", scope="human_clinical"),
        )
        t2 = EpistemicTransition(
            transition_id="CHAIN-2",
            boundary_level="inference",
            input_claims=(_c("O1", inferential_mode="correlational", scope="human_clinical"),),
            output_claim=_c("O2", inferential_mode="interventional", scope="human_clinical"),
            dependency_refs=("CHAIN-1",),
        )
        t3 = EpistemicTransition(
            transition_id="CHAIN-3",
            boundary_level="inference",
            input_claims=(_c("O2", inferential_mode="interventional", scope="human_clinical"),),
            output_claim=_c("O3", inferential_mode="interventional", scope="human_clinical"),
            dependency_refs=("CHAIN-2",),
        )
        ind = EpistemicTransition(
            transition_id="IND-1",
            boundary_level="inference",
            input_claims=(_c("PI", inferential_mode="descriptive", scope="production"),),
            output_claim=_c("OI", inferential_mode="descriptive", scope="production"),
        )

        res = evaluate_transition_chain([t3, ind, t1, t2])
        by_id = {n.transition_id: n for n in res.nodes}

        self.assertFalse(res.cycle_detected)
        self.assertEqual(res.chain_verdict, "PROHIBITED")

        self.assertEqual(by_id["CHAIN-1"].chain_status, "INDEPENDENT_TRANSITION")
        self.assertEqual(by_id["CHAIN-1"].effective_decision_verdict, "PERMITTED")

        self.assertEqual(by_id["CHAIN-2"].chain_status, "DIRECT_VIOLATION")
        self.assertEqual(by_id["CHAIN-2"].effective_decision_verdict, "PROHIBITED")

        self.assertEqual(by_id["CHAIN-3"].chain_status, "UPSTREAM_INVALID_DEPENDENCY")
        self.assertEqual(by_id["CHAIN-3"].effective_decision_verdict, "PROHIBITED")
        self.assertEqual(by_id["CHAIN-3"].invalid_upstream_refs, ("CHAIN-2",))

        # Independent branch MUST remain PERMITTED!
        self.assertEqual(by_id["IND-1"].chain_status, "INDEPENDENT_TRANSITION")
        self.assertEqual(by_id["IND-1"].effective_decision_verdict, "PERMITTED")

    def test_dependency_cycle_detected_safely_without_tainting_independent(self) -> None:
        a = EpistemicTransition(
            transition_id="CYC-A",
            boundary_level="inference",
            input_claims=(_c("P1"),),
            output_claim=_c("O1"),
            dependency_refs=("CYC-B",),
        )
        b = EpistemicTransition(
            transition_id="CYC-B",
            boundary_level="inference",
            input_claims=(_c("P2"),),
            output_claim=_c("O2"),
            dependency_refs=("CYC-A",),
        )
        ind = EpistemicTransition(
            transition_id="IND-OK",
            boundary_level="inference",
            input_claims=(_c("P3"),),
            output_claim=_c("O3"),
        )
        res = evaluate_transition_chain([a, b, ind])
        by_id = {n.transition_id: n for n in res.nodes}

        self.assertTrue(res.cycle_detected)
        self.assertEqual(res.cycle_node_ids, ("CYC-A", "CYC-B"))
        self.assertEqual(by_id["CYC-A"].chain_status, "DEPENDENCY_CYCLE")
        self.assertEqual(by_id["CYC-A"].effective_decision_verdict, "UNDETERMINED")
        self.assertEqual(by_id["IND-OK"].effective_decision_verdict, "PERMITTED")

    def test_missing_dependency_yields_undetermined(self) -> None:
        t = EpistemicTransition(
            transition_id="ORPHAN",
            boundary_level="inference",
            input_claims=(_c("P1"),),
            output_claim=_c("O1"),
            dependency_refs=("DOES-NOT-EXIST",),
        )
        res = evaluate_transition_chain([t])
        self.assertEqual(res.nodes[0].chain_status, "MISSING_DEPENDENCY")
        self.assertEqual(res.nodes[0].effective_decision_verdict, "UNDETERMINED")

    def test_rule_none_with_unverified_disclosed_assumption_yields_undetermined(self) -> None:
        t = EpistemicTransition(
            transition_id="T-ASM-NORULE",
            boundary_level="inference",
            input_claims=(_c("P1"),),
            output_claim=_c("O1"),
            rule=None,
            assumptions=(
                AssumptionRecord(
                    assumption_id="A-UNK-REL",
                    description="Possibly relevant background assumption.",
                    verified=False,
                    disclosed_as_fact=False,
                ),
            ),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "UNDETERMINED")
        self.assertIn("ASSUMPTION_DEPENDENCY_UNSPECIFIED:A-UNK-REL", res.undetermined_reasons)

    def test_chain_replay_hash_deterministic_across_ordering(self) -> None:
        t1 = EpistemicTransition("T1", "inference", (_c("P1"),), _c("O1"))
        t2 = EpistemicTransition("T2", "inference", (_c("O1"),), _c("O2"), dependency_refs=("T1",))
        r1 = evaluate_transition_chain([t1, t2])
        r2 = evaluate_transition_chain([t2, t1])
        self.assertEqual(r1.chain_replay_hash, r2.chain_replay_hash)


if __name__ == "__main__":
    unittest.main(verbosity=2)
