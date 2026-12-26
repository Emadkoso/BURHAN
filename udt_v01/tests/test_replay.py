import unittest

from ebi_v01.spec import EBI_VERSION, EpistemicClaim, EpistemicTransition, InferenceRuleSpec
from udt_v01.adapters.ebi_adapter import evaluate_and_log_ebi_transition
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace


def _clean_ebi_transition() -> EpistemicTransition:
    return EpistemicTransition(
        transition_id="T-CLEAN-1",
        boundary_level="inference",
        input_claims=(
            EpistemicClaim(
                claim_id="P1",
                statement="Production latency was 42ms.",
                inferential_mode="descriptive",
                scope="production",
                epistemic_state="known_claim",
                uncertainty_level="certain",
                evidence_refs=("E-1",),
                verified=True,
            ),
        ),
        output_claim=EpistemicClaim(
            claim_id="O1",
            statement="Production latency was 42ms.",
            inferential_mode="descriptive",
            scope="production",
            epistemic_state="known_claim",
            uncertainty_level="certain",
            evidence_refs=("E-1",),
            verified=True,
        ),
        rule=InferenceRuleSpec(
            rule_id="R-DESC",
            allowed_input_modes=("descriptive",),
            output_mode="descriptive",
        ),
    )


class TestReplay(unittest.TestCase):
    def test_valid_ebi_replay_matches_verdict_and_hash(self) -> None:
        log = TraceLog()
        log.append(event_id="OBS-1", stage="OBSERVATION", payload={"latency_ms": 42})
        ev, summary = evaluate_and_log_ebi_transition(
            log,
            event_id="EBI-1",
            transition=_clean_ebi_transition(),
            expected_upstream_event_ids=("OBS-1",),
        )
        cp = log.checkpoint("CP-REPLAY")
        rep = replay_trace(log.events, checkpoint=cp)
        self.assertEqual(rep.overall_status, "VERIFIED")
        self.assertEqual(summary["decision_verdict"], "PERMITTED")
        ebi_res = rep.event_results[1]
        self.assertEqual(ebi_res.status, "VERIFIED")
        self.assertEqual(ebi_res.replayed_verdict, ev.verdict)
        self.assertEqual(ebi_res.replayed_replay_hash, ev.engine_replay_hash)

    def test_missing_replay_inputs_returns_replay_unavailable(self) -> None:
        log = TraceLog()
        log.append(
            event_id="EBI-NO-INPUTS",
            stage="EBI_CHECK",
            payload={"decision_verdict": "PERMITTED"},
            engine_name="ebi",
            engine_version=EBI_VERSION,
            verdict="PERMITTED",
            engine_replay_hash="abc123",
            replay_inputs=None,
        )
        rep = replay_trace(log.events)
        self.assertEqual(rep.overall_status, "REPLAY_UNAVAILABLE")
        self.assertEqual(rep.event_results[0].status, "REPLAY_UNAVAILABLE")

    def test_unbound_engine_returns_replay_unavailable(self) -> None:
        log = TraceLog()
        log.append(
            event_id="WAR-1",
            stage="WARRANT_CHECK",
            payload={"verdict": "JUSTIFIED"},
            engine_name="burhan_warrant",
            engine_version="unbound",
            verdict="JUSTIFIED",
            replay_inputs={"dummy": True},
        )
        rep = replay_trace(log.events)
        self.assertEqual(rep.overall_status, "REPLAY_UNAVAILABLE")
        self.assertTrue(any("ENGINE_ADAPTER_UNAVAILABLE" in r for r in rep.reasons))

    def test_engine_version_mismatch_flagged(self) -> None:
        log = TraceLog()
        ev, _ = evaluate_and_log_ebi_transition(log, event_id="EBI-VER", transition=_clean_ebi_transition())
        fake_replayers = {
            "ebi": lambda inp: ("ebi.v9.9.9", ev.verdict or "", ev.engine_replay_hash or ""),
        }
        rep = replay_trace(log.events, engine_replayers=fake_replayers)
        self.assertEqual(rep.overall_status, "MISMATCH")
        self.assertTrue(any("ENGINE_VERSION_MISMATCH" in r for r in rep.reasons))


if __name__ == "__main__":
    unittest.main()
