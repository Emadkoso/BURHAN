import pytest
from dataclasses import replace

from burhan.al_mizan import EvidenceItem
from burhan import UnifiedCognitiveKernel, UnifiedCycleResult
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan.tii import TIIEngine
from burhan_warrant.engine import SCHEMA_VERSION
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier, sign_evidence_registry_record
from ebi_v01.spec import (
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)
from gate_v01.policy import GatePolicy


_TEST_ISSUER_KEY = "unified-test-issuer-key-never-used-in-production"


def _warrant_request(*, signed=False):
    request = {
        "schema_version": SCHEMA_VERSION,
        "request_id": "UNIFIED-WARRANT-1",
        "upstream_truth_status": "OK",
        "premises": [{
            "premise_id": "P1",
            "source_id": "S1",
            "verified": True,
            "supports_relation": "interventional",
            "scope": "production",
            "link_status": "explicit",
        }],
        "decision": {
            "target_relation": "interventional",
            "target_scope": "production",
            "error_cost": 0.5,
            "assumptions": [],
        },
        "evidence_registry": [],
        "available_tests": [],
    }
    if signed:
        request["premises"][0]["evidence_span"] = "Host-attested production evidence span."
        request["evidence_registry"] = [
            sign_evidence_registry_record(
                {
                    "evidence_id": "EV-UNIFIED-P1",
                    "premise_id": "P1",
                    "source_id": "S1",
                    "evidence_span": "Host-attested production evidence span.",
                    "verified": True,
                },
                issuer_key_id="unified-test-issuer",
                signing_key=_TEST_ISSUER_KEY,
            )
        ]
    return request


def _test_evidence_verifier():
    return HMACEvidenceRegistryVerifier(
        {"unified-test-issuer": _TEST_ISSUER_KEY}
    )


def _ebi_transition():
    premise = EpistemicClaim(
        claim_id="P1",
        statement="The system is operational.",
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=("E1",),
        verified=True,
    )
    conclusion = EpistemicClaim(
        claim_id="C1",
        statement="The system is operational.",
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=("E1",),
        verified=True,
    )
    return EpistemicTransition(
        transition_id="UNIFIED-EBI-1",
        boundary_level="decision",
        input_claims=(premise,),
        output_claim=conclusion,
        rule=InferenceRuleSpec(
            rule_id="R-DESC",
            allowed_input_modes=("descriptive",),
            output_mode="descriptive",
        ),
        authority=AuthorityContext(
            authority_state="authorized",
            action_scope="run_check",
            granted_scopes=("run_check",),
        ),
    )


def _evidence():
    return [
        EvidenceItem(
            evidence_id="E1",
            source="independently_checked_host",
            quote="The system is operational.",
            confidence=0.99,
            verified=True,
            claim="The system is operational.",
            stance="support",
        )
    ]


def _checker(claim, quote):
    return "SUPPORTS"


def _parsed_semantic_understanding():
    return UniversalSemanticUnderstanding(
        parser=lambda text, **kwargs: {
            "text": text,
            "language_tag": "en",
            "scripts": ["Latin"],
            "intent": {"label": "test_assertion", "confidence": 1.0},
            "status": "parsed",
        }
    )


def _run(kernel, **overrides):
    args = dict(
        observation_id="OBS-UNIFIED-1",
        observation={"text": "The system is operational."},
        source_id="host-source-1",
        claim_id="claim-unified-1",
        claim="The system is operational.",
        proposal={"action": "run_check"},
        evidence=_evidence(),
        ebi_transition=_ebi_transition(),
        warrant_request=_warrant_request(signed=True),
        source_authenticated=True,
        content_verified=True,
        action=lambda: "ACTION_EXECUTED",
    )
    args.update(overrides)
    return kernel.run_cycle(**args)


def test_full_cycle_composes_tii_kae_mizan_truth_ebi_warrant_gate_and_udt():
    kernel = UnifiedCognitiveKernel(
        instance_id="integration-pass",
        semantic_checker=_checker,
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
        evidence_verifier=_test_evidence_verifier(),
        semantic_understanding=_parsed_semantic_understanding(),
    )
    result = _run(kernel)

    assert result.kae_state == "SUPPORTED"
    assert result.al_mizan_decision == "accept"
    assert result.truth_status == "accepted"
    assert result.gate_decision is not None
    assert result.gate_decision.outcome == "ALLOW"
    assert result.gate_decision.allowed is True
    assert result.executed is True
    assert result.action_result == "ACTION_EXECUTED"

    audit = kernel.audit()
    assert audit["udt_integrity"] == "VALID"
    assert audit["cycle"]["cycle_ledger_valid"] is True
    assert audit["cycle"]["evidence"]["ledger_valid"] is True
    assert audit["tii_decision_count"] == 1
    assert isinstance(result, UnifiedCycleResult)


def test_unverified_kae_observation_blocks_before_gate_or_action():
    kernel = UnifiedCognitiveKernel(
        instance_id="integration-fail-closed",
        semantic_checker=_checker,
    )
    called = []
    result = _run(
        kernel,
        action=lambda: called.append("executed"),
        source_authenticated=False,
        content_verified=False,
    )

    assert result.final_outcome == "BLOCK"
    assert result.gate_decision is None
    assert result.executed is False
    assert called == []
    assert any(reason.startswith("KAE_NOT_SUPPORTED:") for reason in result.blocked_reasons)
    assert kernel.audit()["udt_integrity"] == "VALID"


def test_missing_semantic_checker_never_promotes_truth_to_accepted():
    kernel = UnifiedCognitiveKernel(instance_id="truth-check-required")
    called = []
    result = _run(kernel, action=lambda: called.append("executed"))

    assert result.final_outcome == "BLOCK"
    assert result.truth_status == "capability_limited"
    assert result.executed is False
    assert called == []



def test_ebi_prohibited_transition_blocks_action_even_with_supported_evidence():
    kernel = UnifiedCognitiveKernel(
        instance_id="ebi-prohibited",
        semantic_checker=_checker,
        semantic_understanding=_parsed_semantic_understanding(),
    )
    transition = _ebi_transition()
    invalid_output = replace(
        transition.output_claim,
        epistemic_role="hypothesis",
        declared_as_fact=True,
    )
    prohibited = replace(transition, output_claim=invalid_output)
    called = []

    result = _run(
        kernel,
        observation_id="OBS-EBI-PROHIBITED",
        ebi_transition=prohibited,
        action=lambda: called.append("executed"),
    )

    assert result.gate_decision is not None
    assert result.gate_decision.outcome == "BLOCK"
    assert result.gate_decision.ebi_decision_verdict == "PROHIBITED"
    assert result.executed is False
    assert called == []


def test_warrant_scope_mismatch_blocks_action():
    kernel = UnifiedCognitiveKernel(
        instance_id="warrant-scope-mismatch",
        semantic_checker=_checker,
        semantic_understanding=_parsed_semantic_understanding(),
    )
    warrant = _warrant_request()
    warrant["decision"]["target_scope"] = "dev_staging"
    called = []

    result = _run(
        kernel,
        observation_id="OBS-WARRANT-MISMATCH",
        warrant_request=warrant,
        action=lambda: called.append("executed"),
    )

    assert result.gate_decision is not None
    assert result.gate_decision.warrant_verdict == "INSUFFICIENT_WARRANT"
    assert result.gate_decision.outcome == "BLOCK"
    assert result.executed is False
    assert called == []



def test_semantic_frame_and_entity_mentions_flow_into_shared_tii_ledgers():
    def parser(text, *, language_analysis, context):
        return {
            "entities": [
                {"entity_id": "project", "label": "BURHAN", "entity_type": "software"}
            ],
            "intent": {"label": "status_assertion", "confidence": 0.8},
            "confidence": 0.8,
            "confidence_basis": {"parser": "deterministic-test-parser"},
        }

    kernel = UnifiedCognitiveKernel(
        instance_id="semantic-identity-integration",
        semantic_checker=_checker,
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    result = _run(
        kernel,
        observation_id="OBS-SEMANTIC-IDENTITY",
        observation={"text": "BURHAN is being tested"},
        action=None,
    )

    assert result.semantic_status == "parsed"
    assert result.semantic_frame_id == "OBS-SEMANTIC-IDENTITY:semantic-frame"
    assert len(result.semantic_entity_mentions) == 1
    mention = kernel.entity_identity.state["mentions"][result.semantic_entity_mentions[0]]
    assert mention["label"] == "BURHAN"
    assert kernel.audit()["entity_mention_count"] == 1
    assert kernel.audit()["udt_event_count"] >= 4


def test_temporal_fact_ledger_accepts_only_explicit_trusted_host_sources():
    kernel = UnifiedCognitiveKernel(
        instance_id="temporal-fact-integration",
        semantic_checker=_checker,
    )
    first = kernel.record_host_fact(
        entity="project", slot="status", value="prototype",
        turn_id="HOST-FACT-1", source="host_verified_feedback",
    )
    conflict = kernel.record_host_fact(
        entity="project", slot="status", value="released",
        turn_id="HOST-FACT-2", source="host_verified_feedback",
    )

    assert first["status"] == "recorded"
    assert conflict["status"] == "conflict_unconfirmed"
    assert kernel.audit()["temporal_fact_event_count"] == 1

    with pytest.raises(ValueError, match="untrusted source"):
        kernel.record_host_fact(
            entity="project", slot="status", value="released",
            turn_id="MODEL-OUTPUT-1", source="model_output",
        )



def test_agent_brain_uses_shared_tii_and_response_remains_untrusted():
    class FakeAgentBrain:
        def __init__(self):
            self.memory = TIIEngine(ticks_per_game_day=24)

        def run(self, user_input):
            return {
                "response": "The project is released.",
                "tool_events": [],
                "input": user_input,
            }

    brain = FakeAgentBrain()
    kernel = UnifiedCognitiveKernel(
        instance_id="agent-brain-shared-memory",
        tii=brain.memory,
        agent_brain=brain,
        semantic_checker=_checker,
    )
    result = kernel.run_agent_turn(
        "What is the project status?", turn_id="AGENT-TURN-1"
    )

    assert result["agent_result"]["response"] == "The project is released."
    assert kernel.tii is brain.memory
    assert kernel.audit()["agent_brain_attached"] is True
    assert kernel.audit()["udt_event_count"] == 1
    event = kernel.trace.events[-1]
    assert event.stage == "INFERENCE"
    assert event.verdict == "UNKNOWN"
    assert event.payload["model_output_trusted"] is False

    with pytest.raises(ValueError, match="share the same memory"):
        UnifiedCognitiveKernel(
            tii=TIIEngine(ticks_per_game_day=24), agent_brain=brain,
        )



def test_unified_cycle_udt_replay_verifies_chain_and_reports_engine_replay_limits():
    from udt_v01.replay import replay_trace

    kernel = UnifiedCognitiveKernel(
        instance_id="e2e-replay",
        semantic_checker=_checker,
        evidence_verifier=_test_evidence_verifier(),
        semantic_understanding=_parsed_semantic_understanding(),
    )
    result = _run(kernel, observation_id="OBS-E2E-REPLAY", action=None)
    assert result.final_outcome == "ALLOW"

    events = kernel.trace.events
    replay = replay_trace(events)

    # The current unified trace records the complete event chain and references.
    # UDT verifies integrity/gaps for non-engine events; it must not claim to
    # re-execute engines that have no registered replay adapter/inputs.
    assert replay.integrity.status == "VALID"
    assert replay.gaps.status == "COMPLETE"
    assert all(item.status != "TRACE_GAP" for item in replay.event_results)
    assert replay.overall_status in {"VERIFIED", "REPLAY_UNAVAILABLE"}
    assert kernel.audit()["udt_integrity"] == "VALID"


def test_parser_abstention_is_explicit_and_never_promotes_decision():
    kernel = UnifiedCognitiveKernel(
        instance_id="e2e-parser-abstention",
        semantic_checker=_checker,
        semantic_understanding=UniversalSemanticUnderstanding(),
    )
    result = _run(
        kernel,
        observation_id="OBS-E2E-ABSTAIN",
        action=None,
    )

    # Semantic abstention is explicit; other independently verified layers
    # retain their own authority and the absent parser is not fabricated.
    assert result.semantic_status == "abstained"
    assert result.semantic_frame_id == "OBS-E2E-ABSTAIN:semantic-frame"
    assert result.executed is False
    assert kernel.audit()["udt_integrity"] == "VALID"


def test_same_entity_label_in_separate_frames_remains_unresolved_without_host_link():
    def parser(text, *, language_analysis, context):
        return {
            "entities": [
                {"entity_id": "local-entity", "label": "BURHAN", "entity_type": "software"}
            ],
            "intent": {"label": "mention", "confidence": 0.8},
            "confidence": 0.8,
        }

    kernel = UnifiedCognitiveKernel(
        instance_id="e2e-no-auto-merge",
        semantic_checker=_checker,
        semantic_understanding=UniversalSemanticUnderstanding(parser),
    )
    first = _run(kernel, observation_id="OBS-E2E-ENTITY-1", action=None)
    second = _run(kernel, observation_id="OBS-E2E-ENTITY-2", action=None)

    assert first.semantic_entity_mentions[0] != second.semantic_entity_mentions[0]
    assert kernel.entity_identity.resolve_mention(
        first.semantic_entity_mentions[0]
    )["status"] == "unresolved"
    assert kernel.entity_identity.resolve_mention(
        second.semantic_entity_mentions[0]
    )["status"] == "unresolved"
    assert kernel.audit()["udt_integrity"] == "VALID"
