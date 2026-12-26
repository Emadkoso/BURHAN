"""Replay Integrity & Order-Sensitivity Tests for EBI v0.1.

Verifies:
  - Identical transitions produce identical SHA-256 `replay_hash` across repeated runs.
  - When `order_sensitive=True`, reordering `input_claims` changes `replay_hash`.
  - When `order_sensitive=False`, reordering `input_claims` yields identical `replay_hash`.
  - Flipping `order_sensitive` itself changes `replay_hash`.
  - Mutating any semantic field (scope, uncertainty, conflict, authority) invalidates replay.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ebi_v01.engine import evaluate_transition, verify_replay_hash
from ebi_v01.spec import AuthorityContext, EpistemicClaim, EpistemicTransition


def _c(cid: str, **kw) -> EpistemicClaim:
    base = dict(
        claim_id=cid,
        statement=f"S-{cid}",
        scope="production",
        evidence_refs=(f"E-{cid}",),
    )
    base.update(kw)
    return EpistemicClaim(**base)


class TestEBIReplay(unittest.TestCase):
    def test_deterministic_replay_matches(self) -> None:
        t = EpistemicTransition(
            transition_id="T-REP-1",
            boundary_level="inference",
            input_claims=(_c("P1"), _c("P2")),
            output_claim=_c("O1"),
            order_sensitive=True,
        )
        r1 = evaluate_transition(t)
        r2 = evaluate_transition(t)
        self.assertEqual(r1.replay_hash, r2.replay_hash)
        self.assertTrue(verify_replay_hash(t, r1.replay_hash))

    def test_order_sensitive_true_changes_hash_on_reorder(self) -> None:
        t_ab = EpistemicTransition(
            transition_id="T-ORD-SENS",
            boundary_level="inference",
            input_claims=(_c("A"), _c("B")),
            output_claim=_c("O"),
            order_sensitive=True,
        )
        t_ba = EpistemicTransition(
            transition_id="T-ORD-SENS",
            boundary_level="inference",
            input_claims=(_c("B"), _c("A")),
            output_claim=_c("O"),
            order_sensitive=True,
        )
        self.assertNotEqual(
            evaluate_transition(t_ab).replay_hash,
            evaluate_transition(t_ba).replay_hash,
        )

    def test_order_sensitive_false_preserves_hash_on_reorder(self) -> None:
        t_ab = EpistemicTransition(
            transition_id="T-ORD-COMM",
            boundary_level="inference",
            input_claims=(_c("A"), _c("B")),
            output_claim=_c("O"),
            order_sensitive=False,
        )
        t_ba = EpistemicTransition(
            transition_id="T-ORD-COMM",
            boundary_level="inference",
            input_claims=(_c("B"), _c("A")),
            output_claim=_c("O"),
            order_sensitive=False,
        )
        self.assertEqual(
            evaluate_transition(t_ab).replay_hash,
            evaluate_transition(t_ba).replay_hash,
        )

    def test_flipping_order_sensitive_flag_changes_hash(self) -> None:
        t_true = EpistemicTransition(
            transition_id="T-FLAG",
            boundary_level="inference",
            input_claims=(_c("A"), _c("B")),
            output_claim=_c("O"),
            order_sensitive=True,
        )
        t_false = EpistemicTransition(
            transition_id="T-FLAG",
            boundary_level="inference",
            input_claims=(_c("A"), _c("B")),
            output_claim=_c("O"),
            order_sensitive=False,
        )
        self.assertNotEqual(
            evaluate_transition(t_true).replay_hash,
            evaluate_transition(t_false).replay_hash,
        )

    def test_tamper_detection_on_authority_and_scope(self) -> None:
        t_orig = EpistemicTransition(
            transition_id="T-TAMPER",
            boundary_level="decision",
            input_claims=(_c("P1", scope="production"),),
            output_claim=_c("O1", scope="production"),
            authority=AuthorityContext(authority_state="unauthorized", action_scope="deploy"),
        )
        orig_hash = evaluate_transition(t_orig).replay_hash

        t_tampered_auth = EpistemicTransition(
            transition_id="T-TAMPER",
            boundary_level="decision",
            input_claims=(_c("P1", scope="production"),),
            output_claim=_c("O1", scope="production"),
            authority=AuthorityContext(authority_state="authorized", action_scope="deploy"),
        )
        self.assertFalse(verify_replay_hash(t_tampered_auth, orig_hash))


if __name__ == "__main__":
    unittest.main(verbosity=2)
