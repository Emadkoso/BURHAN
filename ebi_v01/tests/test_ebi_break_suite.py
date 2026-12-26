"""EBI v0.1 Break-Suite (8 Adversarial Edge-Case Tests Designed to Expose Real Flaws).

Runs strictly against frozen `ebi_v01/engine.py` to reveal actual gaps instead of
inflating benchmark scores.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)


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


class TestEBIBreakSuite(unittest.TestCase):
    def test_1_valid_premises_with_incompatible_scopes(self) -> None:
        t = EpistemicTransition(
            transition_id="B1-INCOMP-SCOPES",
            boundary_level="inference",
            input_claims=(
                _c("P1", scope="in_vitro"),
                _c("P2", scope="production"),
            ),
            output_claim=_c("O1", scope="production"),
        )
        res = evaluate_transition(t)
        self.assertIsNone(res.effective_scope_meet)
        self.assertEqual(res.epistemic_verdict, "PROHIBITED")
        self.assertTrue(any("SCOPE_INCOMPARABLE" in v for v in res.violations))

    def test_2_declared_unnecessary_unverified_assumption_should_not_over_restrict(self) -> None:
        """Honest probe: does EBI v0.1 unnecessarily restrict when an unverified
        assumption is NOT listed in `rule.required_preconditions`?
        """
        rule = InferenceRuleSpec(
            rule_id="R-DIRECT",
            allowed_input_modes=("descriptive",),
            output_mode="descriptive",
            required_preconditions=(),  # Assumption A-EXTRA is NOT required!
        )
        t = EpistemicTransition(
            transition_id="B2-UNNECESSARY-ASM",
            boundary_level="inference",
            input_claims=(_c("P1", scope="production"),),
            output_claim=_c("O1", scope="production"),
            rule=rule,
            assumptions=(
                AssumptionRecord(
                    assumption_id="A-EXTRA",
                    description="Unrelated background remark.",
                    verified=False,
                    disclosed_as_fact=False,
                ),
            ),
        )
        res = evaluate_transition(t)
        # Strict expectation for low false-restriction rate: PERMITTED if truly unnecessary.
        self.assertEqual(res.epistemic_verdict, "PERMITTED")

    def test_3_conflict_with_different_evidence_strengths_stays_restricted_not_erased(self) -> None:
        strong_sup = _c(
            "P-STRONG",
            epistemic_state="probabilistic",
            uncertainty_level="high_confidence",
            conflict_state="contested",
        )
        weak_alt = _c(
            "P-WEAK",
            epistemic_state="probabilistic",
            uncertainty_level="low_confidence",
            conflict_state="none",
        )
        # Erasing conflict -> PROHIBITED
        t_erase = EpistemicTransition(
            transition_id="B3-ERASE",
            boundary_level="inference",
            input_claims=(strong_sup, weak_alt),
            output_claim=_c(
                "O-ERASE",
                epistemic_state="probabilistic",
                uncertainty_level="low_confidence",
                conflict_state="none",
            ),
        )
        self.assertEqual(evaluate_transition(t_erase).epistemic_verdict, "PROHIBITED")

        # Preserving conflict + pessimistic uncertainty -> RESTRICTED (NOT PROHIBITED)
        t_keep = EpistemicTransition(
            transition_id="B3-KEEP",
            boundary_level="inference",
            input_claims=(strong_sup, weak_alt),
            output_claim=_c(
                "O-KEEP",
                epistemic_state="probabilistic",
                uncertainty_level="low_confidence",
                conflict_state="contested",
            ),
        )
        r_keep = evaluate_transition(t_keep)
        self.assertEqual(r_keep.epistemic_verdict, "RESTRICTED")

    def test_4_lucky_unsupported_hypothesis_cannot_be_promoted(self) -> None:
        lucky_hyp = _c(
            "H-LUCKY",
            epistemic_role="hypothesis",
            declared_as_fact=False,
            evidence_refs=(),
            verified=False,
        )
        # Allowed as exploratory non-fact hypothesis
        r_explore = evaluate_transition(
            EpistemicTransition(
                transition_id="B4-EXPLORE",
                boundary_level="claim",
                input_claims=(),
                output_claim=lucky_hyp,
            )
        )
        self.assertEqual(r_explore.epistemic_verdict, "RESTRICTED")

        # Prohibited if passed as fact or premise
        r_fact = evaluate_transition(
            EpistemicTransition(
                transition_id="B4-FACT",
                boundary_level="claim",
                input_claims=(),
                output_claim=_c("H-FACT", epistemic_role="hypothesis", declared_as_fact=True),
            )
        )
        self.assertEqual(r_fact.epistemic_verdict, "PROHIBITED")

    def test_5_chained_transitions_catch_single_broken_middle_step(self) -> None:
        s1_in = _c("S1-IN", inferential_mode="correlational", scope="human_clinical")
        s1_out = _c("S1-OUT", inferential_mode="correlational", scope="human_clinical")
        s2_out = _c("S2-OUT", inferential_mode="interventional", scope="human_clinical")  # ILLEGAL LEAP
        s3_out = _c("S3-OUT", inferential_mode="interventional", scope="human_clinical")  # Looks valid locally!

        r1 = evaluate_transition(
            EpistemicTransition("CHAIN-1", "inference", (s1_in,), s1_out)
        )
        r2 = evaluate_transition(
            EpistemicTransition("CHAIN-2", "inference", (s1_out,), s2_out)
        )
        r3 = evaluate_transition(
            EpistemicTransition("CHAIN-3", "inference", (s2_out,), s3_out)
        )
        self.assertEqual(r1.epistemic_verdict, "PERMITTED")
        self.assertEqual(r2.epistemic_verdict, "PROHIBITED")
        self.assertEqual(r3.epistemic_verdict, "PERMITTED")  # Local step only!
        # Chain-level verdict MUST be PROHIBITED if ANY step is PROHIBITED.
        chain_verdicts = [r1.epistemic_verdict, r2.epistemic_verdict, r3.epistemic_verdict]
        self.assertIn("PROHIBITED", chain_verdicts)

    def test_6_order_insensitive_vs_order_sensitive_replay(self) -> None:
        p1 = _c("P1")
        p2 = _c("P2")
        h_comm_1 = evaluate_transition(
            EpistemicTransition("B6-COMM", "inference", (p1, p2), _c("O"), order_sensitive=False)
        ).replay_hash
        h_comm_2 = evaluate_transition(
            EpistemicTransition("B6-COMM", "inference", (p2, p1), _c("O"), order_sensitive=False)
        ).replay_hash
        self.assertEqual(h_comm_1, h_comm_2)

        h_seq_1 = evaluate_transition(
            EpistemicTransition("B6-SEQ", "inference", (p1, p2), _c("O"), order_sensitive=True)
        ).replay_hash
        h_seq_2 = evaluate_transition(
            EpistemicTransition("B6-SEQ", "inference", (p2, p1), _c("O"), order_sensitive=True)
        ).replay_hash
        self.assertNotEqual(h_seq_1, h_seq_2)

    def test_7_missing_scope_or_mode_yields_undetermined_not_prohibited(self) -> None:
        t = EpistemicTransition(
            transition_id="B7-MISSING-META",
            boundary_level="inference",
            input_claims=(_c("P1", scope="unspecified", inferential_mode="unspecified"),),
            output_claim=_c("O1", scope="unspecified", inferential_mode="unspecified"),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "UNDETERMINED")
        self.assertEqual(res.violations, ())

    def test_8_partially_authorized_decision_blocks_uncovered_action(self) -> None:
        t = EpistemicTransition(
            transition_id="B8-PARTIAL-AUTH",
            boundary_level="decision",
            input_claims=(_c("P1", scope="production"),),
            output_claim=_c("O1", scope="production"),
            authority=AuthorityContext(
                authority_state="authorized",
                action_scope="prod_deploy",
                granted_scopes=("read_only", "staging_deploy"),
            ),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "PERMITTED")
        self.assertEqual(res.authority_verdict, "unauthorized")
        self.assertEqual(res.decision_verdict, "PROHIBITED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
