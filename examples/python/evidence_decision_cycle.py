"""Offline, one-command signed-evidence -> Warrant -> EBI -> GATE -> UDT demo.

The issuer key below is a public test fixture only. Production hosts must inject
issuer keys from a trusted secret manager/KMS; never copy this key into a real
deployment or accept trust anchors from model-generated request data.
"""
from __future__ import annotations

from burhan import UnifiedCognitiveKernel
from burhan.al_mizan import EvidenceItem
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan_warrant.engine import SCHEMA_VERSION
from burhan_warrant.evidence_attestation import (
    HMACEvidenceRegistryVerifier,
    sign_evidence_registry_record,
)
from ebi_v01.spec import (
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.replay import replay_trace


_DEMO_ISSUER_ID = "burhan-demo-issuer"
_DEMO_ONLY_KEY = "offline-demo-key-do-not-use-in-production"
_CLAIM = "The service health check is passing."
_EVIDENCE_SPAN = "Host-attested demo observation: service health check passed."


def _demo_semantic_parser(text: str, *, language_analysis: dict, context: dict) -> dict:
    """Exact-match parser fixture for this one fixed offline demonstration.

    This is intentionally not a general language parser. Unexpected claims
    abstain; production hosts must provide their own validated parser.
    """
    if text != _CLAIM:
        return {"status": "abstained"}
    return {
        "intent": {"label": "health_check_status_assertion", "confidence": 1.0},
        "confidence": 1.0,
        "confidence_basis": {"parser": "exact-match-offline-demo-fixture"},
        "status": "parsed",
    }


def _signed_warrant_request() -> dict:
    record = sign_evidence_registry_record(
        {
            "evidence_id": "DEMO-EVIDENCE-001",
            "premise_id": "P1",
            "source_id": "demo-host-source",
            "evidence_span": _EVIDENCE_SPAN,
            "verified": True,
        },
        issuer_key_id=_DEMO_ISSUER_ID,
        signing_key=_DEMO_ONLY_KEY,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": "BURHAN-DEMO-WARRANT-001",
        "upstream_truth_status": "OK",
        "premises": [
            {
                "premise_id": "P1",
                "source_id": "demo-host-source",
                "evidence_span": _EVIDENCE_SPAN,
                "verified": True,
                "supports_relation": "interventional",
                "scope": "production",
                "link_status": "explicit",
            }
        ],
        "decision": {
            "target_relation": "interventional",
            "target_scope": "production",
            "error_cost": 0.5,
            "assumptions": [],
        },
        "evidence_registry": [record],
        "available_tests": [],
    }


def _ebi_transition() -> EpistemicTransition:
    premise = EpistemicClaim(
        claim_id="P1",
        statement=_CLAIM,
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=("DEMO-EVIDENCE-001",),
        verified=True,
    )
    conclusion = EpistemicClaim(
        claim_id="C1",
        statement=_CLAIM,
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=("DEMO-EVIDENCE-001",),
        verified=True,
    )
    return EpistemicTransition(
        transition_id="BURHAN-DEMO-EBI-001",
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
            action_scope="run_health_check",
            granted_scopes=("run_health_check",),
        ),
    )


def run_demo() -> dict:
    verifier = HMACEvidenceRegistryVerifier(
        {_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}
    )
    kernel = UnifiedCognitiveKernel(
        instance_id="public-evidence-cycle-demo",
        semantic_checker=lambda claim, quote: "SUPPORTS",
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=_demo_semantic_parser
        ),
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
        evidence_verifier=verifier,
    )
    result = kernel.run_cycle(
        observation_id="BURHAN-DEMO-OBS-001",
        observation={"health_check": "passing"},
        source_id="demo-host-source",
        claim_id="demo-service-health",
        claim=_CLAIM,
        proposal={"action": "run_health_check"},
        evidence=[
            EvidenceItem(
                evidence_id="DEMO-EVIDENCE-001",
                source="independently_checked_demo_host",
                quote=_EVIDENCE_SPAN,
                confidence=0.99,
                verified=True,
                claim=_CLAIM,
                stance="support",
            )
        ],
        ebi_transition=_ebi_transition(),
        warrant_request=_signed_warrant_request(),
        source_authenticated=True,
        content_verified=True,
        action=lambda: "DEMO_ACTION_EXECUTED",
    )

    audit = kernel.audit()
    replay = replay_trace(
        kernel.trace.events,
        engine_replayers={
            WARRANT_ENGINE_NAME: replay_warrant_event,
            EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
        },
    )
    if result.final_outcome != "ALLOW" or not result.executed:
        raise RuntimeError(
            "Demo did not reach ALLOW: " + repr(result.blocked_reasons)
        )
    if audit["udt_integrity"] != "VALID":
        raise RuntimeError("UDT hash-chain integrity failed")
    if replay.integrity.status != "VALID" or replay.gaps.status != "COMPLETE":
        raise RuntimeError("UDT integrity or upstream-gap verification failed")
    if replay.overall_status != "VERIFIED":
        raise RuntimeError(
            "UDT engine replay did not verify: " + repr(replay.reasons)
        )

    return {
        "kernel": kernel,
        "result": result,
        "audit": audit,
        "replay": replay,
    }


def main() -> int:
    report = run_demo()
    result = report["result"]
    replay = report["replay"]
    print("SIGNED EVIDENCE: PASS (offline demo issuer)")
    print("WARRANT:", result.gate_decision.warrant_verdict)
    print("EBI:", result.gate_decision.ebi_decision_verdict)
    print("GATE:", result.gate_decision.outcome)
    print("ACTION:", result.action_result)
    print("UDT HASH CHAIN:", report["audit"]["udt_integrity"])
    print("UDT UPSTREAM GAPS:", replay.gaps.status)
    print("UDT ENGINE REPLAY:", replay.overall_status)
    print("UDT EXECUTION EVENTS:", sum(1 for event in report["kernel"].trace.events if event.stage == "EXECUTION"))
    print("BURHAN EVIDENCE-TO-DECISION DEMO: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
