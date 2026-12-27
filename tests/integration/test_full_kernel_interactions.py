"""Cross-component interaction gates for UnifiedCognitiveKernel.

All fixtures are synthetic and offline. No provider or paid API is invoked.
"""
from __future__ import annotations

from dataclasses import replace
import hashlib
from typing import Optional

import pytest

from burhan import UnifiedCognitiveKernel
from burhan.al_mizan import EvidenceItem
from burhan.entity_identity import EntityIdentityLedger
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan.tii import TIIEngine
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier, sign_evidence_registry_record
from examples.python.evidence_decision_cycle import (
    _CLAIM, _DEMO_ISSUER_ID, _DEMO_ONLY_KEY, _EVIDENCE_SPAN,
    _ebi_transition, _signed_warrant_request,
)
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace


def _kernel(*, semantic_understanding=None):
    return UnifiedCognitiveKernel(
        instance_id="full-kernel-interactions",
        semantic_checker=lambda claim, quote: "SUPPORTS",
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
        evidence_verifier=HMACEvidenceRegistryVerifier(
            {_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}
        ),
        semantic_understanding=(
            semantic_understanding or UniversalSemanticUnderstanding(
                parser=lambda text, **kwargs: {
                    "text": text, "language_tag": "en", "scripts": ["Latin"],
                    "intent": {"label": "test-observation", "confidence": 1.0},
                    "status": "parsed",
                }
            )
        ),
    )


def _evidence(evidence_id="DEMO-EVIDENCE-001", *, stance="support", claim=_CLAIM, entity_mention_ids=()):
    return EvidenceItem(
        evidence_id=evidence_id,
        source="demo-host-source",
        quote=_EVIDENCE_SPAN,
        confidence=0.99,
        verified=True,
        claim=claim,
        stance=stance,
        entity_mention_ids=entity_mention_ids,
    )


def _frame_warrant_request(observation_id, mention_ids, claim=_CLAIM):
    request = _signed_warrant_request()
    record = dict(request["evidence_registry"][0])
    record.pop("signature", None)
    record["evidence_id"] = observation_id + "-EVIDENCE"
    record["polarity"] = "support"
    record["context_binding"] = {
        "semantic_frame_id": observation_id + ":semantic-frame",
        "entity_mention_ids": sorted(mention_ids),
        "claim_sha256": hashlib.sha256(claim.encode("utf-8")).hexdigest(),
    }
    request["evidence_registry"] = [sign_evidence_registry_record(
        record, issuer_key_id=_DEMO_ISSUER_ID, signing_key=_DEMO_ONLY_KEY
    )]
    return request


def _run(kernel, observation_id, *, claim=_CLAIM, evidence=None, action=None, warrant_request=None):
    transition = _ebi_transition()
    if claim != _CLAIM:
        premise = replace(transition.input_claims[0], statement=claim)
        conclusion = replace(transition.output_claim, statement=claim)
        transition = replace(transition, input_claims=(premise,), output_claim=conclusion)
    return kernel.run_cycle(
        observation_id=observation_id,
        observation={"observation_id": observation_id},
        source_id="demo-host-source",
        claim_id=observation_id + ":claim",
        claim=claim,
        proposal={"action": "offline_test_action"},
        evidence=evidence if evidence is not None else [_evidence()],
        ebi_transition=transition,
        warrant_request=warrant_request if warrant_request is not None else _signed_warrant_request(),
        source_authenticated=True,
        content_verified=True,
        action=action,
    )


def _replay(kernel):
    return replay_trace(
        kernel.trace.events,
        engine_replayers={
            WARRANT_ENGINE_NAME: replay_warrant_event,
            EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
        },
    )


def test_frame_local_same_label_evidence_does_not_bleed_into_decision():
    frames = []
    def parser(text, **kwargs):
        entity_id = "same-local-id"
        frames.append(text)
        return {
            "text": text, "language_tag": "en", "scripts": ["Latin"],
            "entities": [{"entity_id": entity_id, "label": "Mercury",
                          "entity_type": "device"}],
            "status": "parsed",
        }

    kernel = _kernel(semantic_understanding=UniversalSemanticUnderstanding(parser=parser))
    calls = []
    mention_a = EntityIdentityLedger._mention_id("FRAME-A:semantic-frame", "same-local-id")
    first = _run(kernel, "FRAME-A",
                 evidence=[_evidence("FRAME-A-EVIDENCE", entity_mention_ids=(mention_a,))],
                 warrant_request=_frame_warrant_request("FRAME-A", (mention_a,)),
                 action=lambda: calls.append("A"))
    second = _run(kernel, "FRAME-B",
                  evidence=[_evidence("FRAME-A-EVIDENCE", entity_mention_ids=(mention_a,))],
                  warrant_request=_frame_warrant_request("FRAME-A", (mention_a,)),
                  action=lambda: calls.append("B"))

    assert first.semantic_entity_mentions != second.semantic_entity_mentions
    assert kernel.entity_identity.resolve_mention(first.semantic_entity_mentions[0])["status"] == "unresolved"
    assert kernel.entity_identity.resolve_mention(second.semantic_entity_mentions[0])["status"] == "unresolved"
    assert first.final_outcome == "ALLOW"
    assert second.final_outcome == "BLOCK"
    assert second.al_mizan_decision == "abstain"
    assert calls == ["A"]
    assert not any(e.event_id == "FRAME-B:warrant" for e in kernel.trace.events)

    # Even correctly scoped AL-MIZAN evidence cannot reuse another frame's
    # signed Warrant premise/context binding.
    mention_c = EntityIdentityLedger._mention_id("FRAME-C:semantic-frame", "same-local-id")
    third = _run(kernel, "FRAME-C",
                  evidence=[_evidence("FRAME-C-EVIDENCE", entity_mention_ids=(mention_c,))],
                  warrant_request=_frame_warrant_request("FRAME-A", (mention_a,)),
                  action=lambda: calls.append("C"))
    assert third.al_mizan_decision == "accept"
    assert third.final_outcome == "BLOCK"
    assert "WARRANT_FRAME_BINDING_MISMATCH" in third.blocked_reasons
    assert calls == ["A"]
    assert not any(e.event_id == "FRAME-C:warrant" for e in kernel.trace.events)


def test_branching_dag_taint_blocks_descendant_without_overblocking_independent_branch():
    kernel = _kernel()
    # Represent the branch topology in the shared TII graph.
    kernel.tii.connect("DAG-T1", "depends_on", "DAG-T2", verified=True)
    kernel.tii.connect("DAG-T2", "depends_on", "DAG-T3", verified=True)
    kernel.tii.connect("DAG-T1", "depends_on", "DAG-IND-1", verified=True)
    kernel.tii.connect("DAG-T2", "depends_on", "DAG-UNVERIFIED-EDGE", verified=False)
    calls = []

    t1 = _run(kernel, "DAG-T1", action=lambda: calls.append("T1"))
    t2 = _run(kernel, "DAG-T2", evidence=[
        _evidence("T2-SUPPORT", stance="support"),
        _evidence("T2-CONTRADICT", stance="contradict"),
    ], action=lambda: calls.append("T2"))
    t3 = _run(kernel, "DAG-T3", action=lambda: calls.append("T3"))
    independent = _run(kernel, "DAG-IND-1", action=lambda: calls.append("IND-1"))
    unverified_edge = _run(kernel, "DAG-UNVERIFIED-EDGE", action=lambda: calls.append("UNVERIFIED"))

    assert t1.final_outcome == "ALLOW"
    assert t2.final_outcome == "BLOCK"
    assert t3.final_outcome == "BLOCK"
    assert any(reason.startswith("DEPENDENCY_TAINTED:DAG-T2") for reason in t3.blocked_reasons)
    assert independent.final_outcome == "ALLOW"
    assert unverified_edge.final_outcome == "ALLOW"
    tainted = kernel.tii.working_memory["burhan_dependency_taint_v1"]["tainted"]
    assert set(tainted) == {"DAG-T2", "DAG-T3"}
    restored = TIIEngine.from_dict(kernel.tii.to_dict())
    assert restored.working_memory["burhan_dependency_taint_v1"]["tainted"] == tainted
    assert calls == ["T1", "IND-1", "UNVERIFIED"]


def test_parser_abstention_never_promotes_to_decision_or_execution():
    kernel = _kernel(semantic_understanding=UniversalSemanticUnderstanding())  # explicit parser abstention
    calls = []
    result = _run(kernel, "ABSTAIN-001", action=lambda: calls.append("executed"))

    assert result.semantic_status == "abstained"
    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert calls == []
    assert any("SEMANTIC_ABSTAINED" in reason for reason in result.blocked_reasons)
    assert kernel.audit()["udt_integrity"] == "VALID"
    assert _replay(kernel).overall_status == "VERIFIED"


def test_conflict_then_new_signed_run_preserves_old_conflict_event_and_replays():
    kernel = _kernel()
    calls = []
    contested = _run(
        kernel, "LIFECYCLE-CONFLICT",
        evidence=[_evidence("LIFE-SUPPORT"), _evidence("LIFE-CONTRADICT", stance="contradict")],
        action=lambda: calls.append("contested"),
    )
    conflict_id = "LIFECYCLE-CONFLICT:kernel-decision"
    conflict_before = next(e for e in kernel.trace.events if e.event_id == conflict_id)

    resolved = _run(kernel, "LIFECYCLE-RESOLVED",
                    evidence=[_evidence("LIFE-RESOLVED")],
                    action=lambda: calls.append("resolved"))

    conflict_after = next(e for e in kernel.trace.events if e.event_id == conflict_id)
    assert contested.final_outcome == "BLOCK"
    assert resolved.final_outcome == "ALLOW"
    assert calls == ["resolved"]
    assert conflict_after == conflict_before
    assert _replay(kernel).overall_status == "VERIFIED"


def test_checkpoint_detects_payload_tamper_and_missing_evidence_check_event():
    kernel = _kernel()
    result = _run(kernel, "CHECKPOINT-ALLOW", action=lambda: "ok")
    assert result.final_outcome == "ALLOW"
    assert result.executed is True
    events = kernel.trace.events
    cp = kernel.trace.checkpoint("full-kernel-interactions-checkpoint")

    tampered = list(events)
    target_index = next(i for i, event in enumerate(tampered) if event.stage == "EXECUTION")
    target = tampered[target_index]
    payload = dict(target.payload)
    payload["status"] = "FAILED"
    tampered[target_index] = replace(target, payload=payload)
    tamper_report = replay_trace(
        tampered, checkpoint=cp,
        engine_replayers={WARRANT_ENGINE_NAME: replay_warrant_event,
                          EBI_ADAPTER_ENGINE_NAME: replay_ebi_event},
    )
    assert tamper_report.overall_status != "VERIFIED"
    assert tamper_report.integrity.status == "TAMPER_DETECTED"

    without_evidence = tuple(event for event in events if event.stage != "EVIDENCE_CHECK")
    gap_report = replay_trace(
        without_evidence, checkpoint=cp,
        engine_replayers={WARRANT_ENGINE_NAME: replay_warrant_event,
                          EBI_ADAPTER_ENGINE_NAME: replay_ebi_event},
    )
    assert gap_report.overall_status != "VERIFIED"
    assert gap_report.integrity.status in {"TAMPER_DETECTED", "TRUNCATION_DETECTED"}
