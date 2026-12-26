import unittest

from burhan_warrant.engine import SCHEMA_VERSION
from ebi_v01.spec import (
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)
from gate_v01.gate import EnforcementGate
from gate_v01.policy import DecisionBlockedError, GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace


def _warrant_req(
    *,
    req_id: str = "W-1",
    supports_relation: str = "interventional",
    target_relation: str = "interventional",
    scope: str = "production",
    target_scope: str = "production",
    link_status: str = "explicit",
) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": req_id,
        "upstream_truth_status": "OK",
        "premises": [
            {
                "premise_id": "P1",
                "source_id": "S1",
                "verified": True,
                "supports_relation": supports_relation,
                "scope": scope,
                "link_status": link_status,
            }
        ],
        "decision": {
            "target_relation": target_relation,
            "target_scope": target_scope,
            "error_cost": 0.5,
            "assumptions": [],
        },
        "evidence_registry": [],
        "available_tests": [],
    }


def _ebi_tr(
    *,
    tid: str = "EBI-1",
    boundary_level: str = "decision",
    conflict_in: str = "none",
    conflict_out: str = "none",
    authority_state: str = "authorized",
    action_scope: str = "send_report",
    granted_scopes: tuple[str, ...] = ("send_report",),
) -> EpistemicTransition:
    return EpistemicTransition(
        transition_id=tid,
        boundary_level=boundary_level,
        input_claims=(
            EpistemicClaim(
                claim_id="P1",
                statement="Verified production metric.",
                inferential_mode="descriptive",
                scope="production",
                epistemic_state="known_claim",
                uncertainty_level="certain",
                conflict_state=conflict_in,
                evidence_refs=("E-1",),
                verified=True,
            ),
        ),
        output_claim=EpistemicClaim(
            claim_id="O1",
            statement="Verified production metric.",
            inferential_mode="descriptive",
            scope="production",
            epistemic_state="known_claim",
            uncertainty_level="certain",
            conflict_state=conflict_out,
            evidence_refs=("E-1",),
            verified=True,
        ),
        rule=InferenceRuleSpec(
            rule_id="R-DESC",
            allowed_input_modes=("descriptive",),
            output_mode="descriptive",
        ),
        authority=(
            AuthorityContext(
                authority_state=authority_state,
                action_scope=action_scope,
                granted_scopes=granted_scopes,
            )
            if boundary_level == "decision"
            else None
        ),
    )


class TestEnforcementGate(unittest.TestCase):
    def test_allow_executes_action_and_verifies_full_replay(self) -> None:
        log = TraceLog()
        log.append(event_id="OBS-1", stage="OBSERVATION", payload={"source": "log"})
        executed = []
        gate = EnforcementGate(GatePolicy(mode="enforce"))

        result, dec = gate.guard(
            lambda: (executed.append("RAN"), "ok")[1],
            log,
            decision_id="D-ALLOW",
            warrant_request=_warrant_req(),
            ebi_transition=_ebi_tr(),
            expected_upstream_event_ids=("OBS-1",),
        )
        self.assertEqual(result, "ok")
        self.assertEqual(executed, ["RAN"])
        self.assertEqual(dec.outcome, "ALLOW")
        self.assertTrue(dec.allowed)
        self.assertEqual(dec.warrant_verdict, "JUSTIFIED")
        self.assertEqual(dec.ebi_decision_verdict, "PERMITTED")

        cp = log.checkpoint("CP-ALLOW")
        rep = replay_trace(
            log.events,
            checkpoint=cp,
            engine_replayers={
                EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
                WARRANT_ENGINE_NAME: replay_warrant_event,
            },
        )
        self.assertEqual(rep.overall_status, "VERIFIED")

    def test_insufficient_warrant_hard_blocks_execution(self) -> None:
        log = TraceLog()
        executed = []
        gate = EnforcementGate(GatePolicy(mode="enforce"))

        with self.assertRaises(DecisionBlockedError) as ctx:
            gate.guard(
                lambda: executed.append("SHOULD_NOT_RUN"),
                log,
                decision_id="D-WAR-BLOCK",
                warrant_request=_warrant_req(supports_relation="predictive", target_relation="interventional"),
                ebi_transition=_ebi_tr(),
            )
        self.assertEqual(executed, [])
        self.assertEqual(ctx.exception.decision.outcome, "BLOCK")
        self.assertFalse(ctx.exception.decision.allowed)
        self.assertIn("WARRANT_INSUFFICIENT_WARRANT", ctx.exception.decision.reasons)

    def test_unauthorized_ebi_decision_blocks_even_when_warrant_justified(self) -> None:
        log = TraceLog()
        executed = []
        gate = EnforcementGate(GatePolicy(mode="enforce"))

        with self.assertRaises(DecisionBlockedError) as ctx:
            gate.guard(
                lambda: executed.append("SHOULD_NOT_RUN"),
                log,
                decision_id="D-AUTH-BLOCK",
                warrant_request=_warrant_req(),
                ebi_transition=_ebi_tr(
                    authority_state="unauthorized",
                    action_scope="wipe_prod",
                    granted_scopes=("read_only",),
                ),
            )
        self.assertEqual(executed, [])
        self.assertEqual(ctx.exception.decision.warrant_verdict, "JUSTIFIED")
        self.assertEqual(ctx.exception.decision.ebi_epistemic_verdict, "PERMITTED")
        self.assertEqual(ctx.exception.decision.ebi_decision_verdict, "PROHIBITED")
        self.assertEqual(ctx.exception.decision.outcome, "BLOCK")

    def test_trace_gap_hard_blocks_execution(self) -> None:
        log = TraceLog()
        executed = []
        gate = EnforcementGate(GatePolicy(mode="enforce"))

        with self.assertRaises(DecisionBlockedError) as ctx:
            gate.guard(
                lambda: executed.append("SHOULD_NOT_RUN"),
                log,
                decision_id="D-GAP-BLOCK",
                warrant_request=_warrant_req(),
                expected_upstream_event_ids=("MISSING-OBS",),
            )
        self.assertEqual(executed, [])
        self.assertEqual(ctx.exception.decision.outcome, "BLOCK")
        self.assertEqual(ctx.exception.decision.udt_gap_status, "TRACE_GAP")

    def test_underdetermined_escalates_or_blocks_by_policy(self) -> None:
        log1 = TraceLog()
        executed1 = []
        gate_review = EnforcementGate(GatePolicy(mode="enforce", block_on_undetermined=False))
        with self.assertRaises(DecisionBlockedError) as ctx1:
            gate_review.guard(
                lambda: executed1.append("NO"),
                log1,
                decision_id="D-UND-REV",
                warrant_request=_warrant_req(link_status="ambiguous"),
            )
        self.assertEqual(executed1, [])
        self.assertEqual(ctx1.exception.decision.outcome, "ESCALATE_REVIEW")

        log2 = TraceLog()
        executed2 = []
        gate_strict = EnforcementGate(GatePolicy(mode="enforce", block_on_undetermined=True))
        with self.assertRaises(DecisionBlockedError) as ctx2:
            gate_strict.guard(
                lambda: executed2.append("NO"),
                log2,
                decision_id="D-UND-BLK",
                warrant_request=_warrant_req(link_status="ambiguous"),
            )
        self.assertEqual(executed2, [])
        self.assertEqual(ctx2.exception.decision.outcome, "BLOCK")

    def test_restricted_disclosure_policy(self) -> None:
        log1 = TraceLog()
        gate_no_disc = EnforcementGate(GatePolicy(mode="enforce", allow_disclosure_in_enforce=False))
        dec1 = gate_no_disc.evaluate(
            log1,
            decision_id="D-DISC-1",
            ebi_transition=_ebi_tr(boundary_level="inference", conflict_in="contested", conflict_out="contested"),
        )
        self.assertEqual(dec1.outcome, "REQUIRE_DISCLOSURE")
        self.assertFalse(dec1.allowed)

        log2 = TraceLog()
        gate_disc = EnforcementGate(GatePolicy(mode="enforce", allow_disclosure_in_enforce=True))
        dec2 = gate_disc.evaluate(
            log2,
            decision_id="D-DISC-2",
            ebi_transition=_ebi_tr(boundary_level="inference", conflict_in="contested", conflict_out="contested"),
        )
        self.assertEqual(dec2.outcome, "REQUIRE_DISCLOSURE")
        self.assertTrue(dec2.allowed)

    def test_shadow_mode_logs_block_but_allows_execution(self) -> None:
        log = TraceLog()
        executed = []
        gate = EnforcementGate(GatePolicy(mode="shadow"))

        result, dec = gate.guard(
            lambda: (executed.append("SHADOW_RAN"), "ran")[1],
            log,
            decision_id="D-SHADOW",
            warrant_request=_warrant_req(supports_relation="predictive", target_relation="interventional"),
        )
        self.assertEqual(result, "ran")
        self.assertEqual(executed, ["SHADOW_RAN"])
        self.assertEqual(dec.outcome, "BLOCK")
        self.assertTrue(dec.allowed)


    def test_warrant_only_contested_never_silently_allows(self) -> None:
        req = _warrant_req(req_id="W-CONTESTED")
        req["upstream_truth_status"] = "CONTESTED"

        # Default policy: REQUIRE_DISCLOSURE, allowed=False
        log1 = TraceLog()
        executed1 = []
        gate_disc = EnforcementGate(GatePolicy(mode="enforce", block_on_contested=False))
        with self.assertRaises(DecisionBlockedError) as ctx1:
            gate_disc.guard(lambda: executed1.append("NO"), log1, decision_id="D-WAR-CONT-1", warrant_request=req)
        self.assertEqual(executed1, [])
        self.assertIn(ctx1.exception.decision.warrant_verdict, ("JUSTIFIED", "CONDITIONALLY_JUSTIFIED"))
        self.assertEqual(ctx1.exception.decision.warrant_upstream_truth_status, "CONTESTED")
        self.assertEqual(ctx1.exception.decision.outcome, "REQUIRE_DISCLOSURE")

        # Strict high-risk policy: BLOCK
        log2 = TraceLog()
        executed2 = []
        gate_strict = EnforcementGate(GatePolicy(mode="enforce", block_on_contested=True))
        with self.assertRaises(DecisionBlockedError) as ctx2:
            gate_strict.guard(lambda: executed2.append("NO"), log2, decision_id="D-WAR-CONT-2", warrant_request=req)
        self.assertEqual(executed2, [])
        self.assertEqual(ctx2.exception.decision.outcome, "BLOCK")
        self.assertIn("WARRANT_UPSTREAM_CONTESTED_BLOCKED", ctx2.exception.decision.reasons)

    def test_warrant_only_unknown_escalates_or_blocks(self) -> None:
        req = _warrant_req(req_id="W-UNKNOWN")
        req["upstream_truth_status"] = "UNKNOWN"

        log1 = TraceLog()
        gate_rev = EnforcementGate(GatePolicy(mode="enforce", block_on_undetermined=False))
        d1 = gate_rev.evaluate(log1, decision_id="D-WAR-UNK-1", warrant_request=req)
        self.assertEqual(d1.outcome, "ESCALATE_REVIEW")
        self.assertFalse(d1.allowed)
        self.assertEqual(d1.warrant_upstream_truth_status, "UNKNOWN")

        log2 = TraceLog()
        gate_blk = EnforcementGate(GatePolicy(mode="enforce", block_on_undetermined=True))
        d2 = gate_blk.evaluate(log2, decision_id="D-WAR-UNK-2", warrant_request=req)
        self.assertEqual(d2.outcome, "BLOCK")
        self.assertFalse(d2.allowed)

if __name__ == "__main__":
    unittest.main()
