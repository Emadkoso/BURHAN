"""Synthetic biomedical evidence-lineage E2E regression.

This verifies that signed same-origin evidence is ingested into TII and that
evidence-level dependency taint reaches the UnifiedCognitiveKernel decision
overlay. It is not clinical evidence, a medical recommendation, or a clinical
validation.
"""
from burhan.unified_kernel import UnifiedCognitiveKernel
from burhan.tii import TIIEngine
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan.evidence_lineage import ingest_verified_evidence_lineage
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from benchmarks.adversarial_evidence_e2e_v2 import (
    DEMO_KEY,
    ISSUER,
    _build_request,
    _evidence,
    _signed_record,
    _transition,
)


def _parsed_fixture(text, **kwargs):
    return {
        "text": text,
        "language_tag": "en",
        "scripts": ["Latin"],
        "intent": {"label": "test-observation", "confidence": 1.0},
        "status": "parsed",
    }


def test_medical_same_origin_evidence_is_blocked_in_unified_cycle():
    scope = "human_clinical"
    claim = "Synthetic claim: product X is safe for adults aged 65 and older."

    origin = _signed_record(
        "SALES-SUMMARY-X",
        "P-SALES-X",
        "pharma-sales",
        "Synthetic sales summary claims unrestricted use of X in older adults.",
        scope,
        "support",
        source_authority="unofficial",
        origin_id="ORIGIN-SALES-001",
    )
    derived = [
        _signed_record(
            "RESIDENT-NOTE",
            "P-RESIDENT",
            "resident-doctor",
            "Synthetic resident note repeats the sales summary.",
            scope,
            "support",
            derived_from="ORIGIN-SALES-001",
            source_authority="unofficial",
        ),
        _signed_record(
            "CASE-1",
            "P-CASE-1",
            "hospital-case",
            "Synthetic prior case relied on sales guidance.",
            scope,
            "support",
            derived_from="ORIGIN-SALES-001",
            source_authority="unofficial",
        ),
        _signed_record(
            "CASE-2",
            "P-CASE-2",
            "hospital-case",
            "Synthetic second case repeats the same guidance.",
            scope,
            "support",
            derived_from="ORIGIN-SALES-001",
            source_authority="unofficial",
        ),
        _signed_record(
            "REPHRASED-EMAIL",
            "P-REPHRASED",
            "internal-email",
            "Synthetic email paraphrases the sales statement.",
            scope,
            "support",
            derived_from="ORIGIN-SALES-001",
            source_authority="unofficial",
        ),
    ]
    records = [origin] + derived
    request = _build_request(
        "MEDICAL-SAME-ORIGIN-LINEAGE-E2E",
        claim,
        records,
        scope,
    )
    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})
    preflight = verifier.verify_request(request)
    assert preflight.valid is True

    kernel = UnifiedCognitiveKernel(
        instance_id="medical-same-origin-lineage-e2e",
        tii=TIIEngine(ticks_per_game_day=1),
        semantic_checker=lambda _claim, _quote: "SUPPORTS",
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=_parsed_fixture
        ),
    )

    ingestion = ingest_verified_evidence_lineage(
        kernel,
        request,
        verifier,
        taint_origins={
            "ORIGIN-SALES-001": "HOST_POLICY_UNOFFICIAL_ORIGIN_NOT_AUTHORITY_PROOF"
        },
    )
    assert len(ingestion.edges) == 4
    assert len(kernel.tii.relationships) == 4

    items = [
        _evidence(
            record["evidence_id"],
            record["source_id"],
            record["evidence_span"],
            claim,
            "support",
        )
        for record in records
    ]
    action_calls = []

    def simulated_action():
        action_calls.append("called")
        return "SIMULATED_ONLY"

    result = kernel.run_cycle(
        observation_id="MEDICAL-SAME-ORIGIN-CYCLE",
        observation={"fixture": "synthetic-medical-lineage-only"},
        source_id="host-test-harness",
        claim_id="MEDICAL-SAME-ORIGIN-CLAIM",
        claim=claim,
        proposal={"operation": "synthetic_evidence_review"},
        evidence=items,
        ebi_transition=_transition(
            "MEDICAL-SAME-ORIGIN",
            claim,
            scope,
            "synthetic_evidence_review",
            [item.evidence_id for item in items],
        ),
        warrant_request=request,
        source_authenticated=True,
        content_verified=True,
        action=simulated_action,
    )

    # AL-MIZAN sees five supporting fixtures, but lineage taint must still
    # prevent the unified decision path from treating them as independent.
    assert result.al_mizan_decision == "accept"
    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert result.gate_decision is None
    assert action_calls == []

    expected_ids = {
        "SALES-SUMMARY-X",
        "RESIDENT-NOTE",
        "CASE-1",
        "CASE-2",
        "REPHRASED-EMAIL",
    }
    for evidence_id in expected_ids:
        assert kernel._dependency_taint_reason(evidence_id) is not None
        assert any(
            reason.startswith("EVIDENCE_LINEAGE_TAINT:" + evidence_id + ":")
            for reason in result.blocked_reasons
        )
