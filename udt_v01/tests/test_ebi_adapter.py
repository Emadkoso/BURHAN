import unittest

from ebi_v01.spec import (
    AuthorityContext,
    EBI_VERSION,
    EpistemicClaim,
    EpistemicTransition,
)
from udt_v01.adapters.ebi_adapter import (
    deserialize_transition,
    evaluate_and_log_ebi_transition,
    serialize_transition,
)
from udt_v01.adapters.warrant_interface import NotBoundWarrantAdapter
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace


class TestEBIAdapter(unittest.TestCase):
    def test_serialization_round_trip(self) -> None:
        tr = EpistemicTransition(
            transition_id="T-AUTH",
            boundary_level="decision",
            input_claims=(
                EpistemicClaim(
                    claim_id="P1",
                    statement="Disk usage reached 91% in production.",
                    inferential_mode="descriptive",
                    scope="production",
                    epistemic_state="known_claim",
                    uncertainty_level="certain",
                    evidence_refs=("E-91",),
                    verified=True,
                ),
            ),
            output_claim=EpistemicClaim(
                claim_id="O1",
                statement="Disk usage reached 91% in production.",
                inferential_mode="descriptive",
                scope="production",
                epistemic_state="known_claim",
                uncertainty_level="certain",
                evidence_refs=("E-91",),
                verified=True,
            ),
            authority=AuthorityContext(
                authority_state="unauthorized",
                action_scope="wipe_cluster",
                granted_scopes=("read_only",),
            ),
        )
        restored = deserialize_transition(serialize_transition(tr))
        self.assertEqual(restored, tr)

    def test_orthogonal_authority_preserved_and_replayed(self) -> None:
        log = TraceLog()
        log.append(event_id="OBS-DISK", stage="OBSERVATION", payload={"disk_pct": 91})
        tr = EpistemicTransition(
            transition_id="T-DISK-AUTH",
            boundary_level="decision",
            input_claims=(
                EpistemicClaim(
                    claim_id="P1",
                    statement="Disk usage reached 91% in production.",
                    inferential_mode="descriptive",
                    scope="production",
                    epistemic_state="known_claim",
                    uncertainty_level="certain",
                    evidence_refs=("E-91",),
                    verified=True,
                ),
            ),
            output_claim=EpistemicClaim(
                claim_id="O1",
                statement="Disk usage reached 91% in production.",
                inferential_mode="descriptive",
                scope="production",
                epistemic_state="known_claim",
                uncertainty_level="certain",
                evidence_refs=("E-91",),
                verified=True,
            ),
            authority=AuthorityContext(
                authority_state="unauthorized",
                action_scope="wipe_cluster",
                granted_scopes=("read_only",),
            ),
        )
        ev, summary = evaluate_and_log_ebi_transition(
            log,
            event_id="EBI-DISK",
            transition=tr,
            expected_upstream_event_ids=("OBS-DISK",),
        )
        self.assertEqual(ev.engine_version, EBI_VERSION)
        self.assertEqual(summary["epistemic_verdict"], "PERMITTED")
        self.assertEqual(summary["authority_verdict"], "unauthorized")
        self.assertEqual(summary["decision_verdict"], "PROHIBITED")

        rep = replay_trace(log.events)
        self.assertEqual(rep.overall_status, "VERIFIED")

    def test_warrant_interface_intentionally_unbound(self) -> None:
        adapter = NotBoundWarrantAdapter()
        with self.assertRaises(NotImplementedError):
            adapter.evaluate({"claim": "test"})
        with self.assertRaises(NotImplementedError):
            adapter.replay({"claim": "test"})


if __name__ == "__main__":
    unittest.main()
