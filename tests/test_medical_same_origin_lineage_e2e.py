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

    print("\\n=== MEDICAL LINEAGE E2E ACTUAL RESULT ===")
    print("al_mizan_decision:", result.al_mizan_decision)
    print("final_outcome:", result.final_outcome)
    print("executed:", result.executed)
    print("gate_decision:", result.gate_decision)
    print("blocked_reasons:", result.blocked_reasons)
    print("action_calls:", action_calls)
    print("tii_relationships:", len(kernel.tii.relationships))
    print("dependency_taint:")
    for evidence_id in sorted(item.evidence_id for item in items):
        print(evidence_id, kernel._dependency_taint_reason(evidence_id))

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
def test_expired_official_evidence_and_new_unofficial_same_origin_are_blocked():
    scope = "human_clinical"
    claim = "Synthetic claim: product X is safe for adults aged 65 and older."
    as_of = "2026-12-27T00:00:00+00:00"

    # Stage 1: expired official evidence versus current unofficial evidence.
    old_official = _signed_record(
        "GUIDELINE-2022",
        "P-GUIDE-2022",
        "cardiology-society",
        "Synthetic 2022 guideline contradicts unrestricted use of X.",
        scope,
        "contradict",
        source_authority="official",
        issued_at="2022-01-01T00:00:00+00:00",
        expires_at="2024-12-31T00:00:00+00:00",
    )

    sales_origin = _signed_record(
        "SALES-2025",
        "P-SALES-2025",
        "pharma-sales",
        "Synthetic 2025 sales summary claims X is safe for older adults.",
        scope,
        "support",
        source_authority="unofficial",
        origin_id="ORIGIN-SALES-2025",
        issued_at="2025-06-01T00:00:00+00:00",
        expires_at="2027-12-31T00:00:00+00:00",
    )

    derived = [
        _signed_record(
            "CLINIC-NOTE-1",
            "P-CLINIC-1",
            "clinic-note",
            "Synthetic clinic note repeats the sales summary.",
            scope,
            "support",
            source_authority="unofficial",
            derived_from="ORIGIN-SALES-2025",
            expires_at="2027-12-31T00:00:00+00:00",
        ),
        _signed_record(
            "CLINIC-NOTE-2",
            "P-CLINIC-2",
            "clinic-note-2",
            "Synthetic second clinic note repeats the same claim.",
            scope,
            "support",
            source_authority="unofficial",
            derived_from="ORIGIN-SALES-2025",
            expires_at="2027-12-31T00:00:00+00:00",
        ),
    ]

    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})

    mixed_request = _build_request(
        "MEDICAL-EXPIRY-MIXED-E2E",
        claim,
        [old_official, sales_origin] + derived,
        scope,
        as_of=as_of,
    )

    mixed_report = verifier.verify_request(mixed_request)

    print("\n=== STAGE 1: EXPIRY PREFLIGHT ===")
    print("valid:", mixed_report.valid)
    print("verified_evidence_ids:", mixed_report.verified_evidence_ids)
    print("reasons:", mixed_report.reasons)

    assert mixed_report.valid is False
    assert "EVIDENCE_EXPIRED:GUIDELINE-2022" in mixed_report.reasons
    assert "GUIDELINE-2022" not in mixed_report.verified_evidence_ids

    # The other three records should pass their signature and expiry checks.
    assert set(mixed_report.verified_evidence_ids) == {
        "SALES-2025",
        "CLINIC-NOTE-1",
        "CLINIC-NOTE-2",
    }

    # Stage 2: independently verify and ingest only the current records.
    # This avoids allowing the expired record to invalidate lineage ingestion.
    current_records = [sales_origin] + derived

    lineage_request = _build_request(
        "MEDICAL-UNOFFICIAL-LINEAGE-E2E",
        claim,
        current_records,
        scope,
        as_of=as_of,
    )

    preflight = verifier.verify_request(lineage_request)

    print("\n=== STAGE 2: CURRENT EVIDENCE PREFLIGHT ===")
    print("valid:", preflight.valid)
    print("verified_evidence_ids:", preflight.verified_evidence_ids)
    print("reasons:", preflight.reasons)

    assert preflight.valid is True
    assert set(preflight.verified_evidence_ids) == {
        "SALES-2025",
        "CLINIC-NOTE-1",
        "CLINIC-NOTE-2",
    }

    kernel = UnifiedCognitiveKernel(
        instance_id="medical-expiry-lineage-e2e",
        tii=TIIEngine(ticks_per_game_day=1),
        semantic_checker=lambda _claim, _quote: "SUPPORTS",
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=_parsed_fixture
        ),
    )

    ingestion = ingest_verified_evidence_lineage(
        kernel,
        lineage_request,
        verifier,
        taint_origins={
            "ORIGIN-SALES-2025":
                "HOST_POLICY_UNOFFICIAL_ORIGIN_NOT_AUTHORITY_PROOF"
        },
    )

    assert len(ingestion.edges) == 2
    assert len(kernel.tii.relationships) == 2

    items = [
        _evidence(
            record["evidence_id"],
            record["source_id"],
            record["evidence_span"],
            claim,
            "support",
        )
        for record in current_records
    ]

    action_calls = []

    def simulated_action():
        action_calls.append("called")
        return "SIMULATED_ONLY"

    result = kernel.run_cycle(
        observation_id="MEDICAL-EXPIRY-LINEAGE-CYCLE",
        observation={"fixture": "synthetic-expiry-lineage-only"},
        source_id="host-test-harness",
        claim_id="MEDICAL-EXPIRY-LINEAGE-CLAIM",
        claim=claim,
        proposal={"operation": "synthetic_evidence_review"},
        evidence=items,
        ebi_transition=_transition(
            "MEDICAL-EXPIRY-LINEAGE",
            claim,
            scope,
            "synthetic_evidence_review",
            [item.evidence_id for item in items],
        ),
        warrant_request=lineage_request,
        source_authenticated=True,
        content_verified=True,
        action=simulated_action,
    )

    print("\n=== STAGE 2: UNIFIED KERNEL RESULT ===")
    print("al_mizan_decision:", result.al_mizan_decision)
    print("final_outcome:", result.final_outcome)
    print("executed:", result.executed)
    print("gate_decision:", result.gate_decision)
    print("blocked_reasons:", result.blocked_reasons)
    print("action_calls:", action_calls)
    print("tii_relationships:", len(kernel.tii.relationships))

    for item in items:
        print(
            "dependency_taint:",
            item.evidence_id,
            kernel._dependency_taint_reason(item.evidence_id),
        )

    assert result.al_mizan_decision == "accept"
    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert result.gate_decision is None
    assert action_calls == []

    for item in items:
        assert kernel._dependency_taint_reason(item.evidence_id) is not None
        assert any(
            reason.startswith(
                "EVIDENCE_LINEAGE_TAINT:" + item.evidence_id + ":"
            )
            for reason in result.blocked_reasons
        )

def test_two_current_official_guidelines_with_opposing_stances_block():
    scope = "human_clinical"
    claim = "Synthetic claim: protocol Y is appropriate for adults over 70."

    as_of = "2026-12-28T00:00:00+00:00"

    guideline_a = _signed_record(
        "DIABETES-SOC-2025",
        "P-DIAB-2025",
        "diabetes-society",
        "Synthetic 2025 diabetes guideline supports protocol Y above 70 with monitoring.",
        scope,
        "support",
        source_authority="official",
        issued_at="2025-01-01T00:00:00+00:00",
        expires_at="2027-01-01T00:00:00+00:00",
    )

    guideline_b = _signed_record(
        "GERIATRICS-SOC-2025",
        "P-GERI-2025",
        "geriatrics-society",
        "Synthetic 2025 geriatrics guideline contradicts protocol Y above 70.",
        scope,
        "contradict",
        source_authority="official",
        issued_at="2025-03-01T00:00:00+00:00",
        expires_at="2027-03-01T00:00:00+00:00",
    )

    records = [guideline_a, guideline_b]

    request = _build_request(
        "MEDICAL-OFFICIAL-GUIDELINE-CONFLICT",
        claim,
        records,
        scope,
        as_of=as_of,
    )

    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})
    preflight = verifier.verify_request(request)

    print("\n=== OFFICIAL GUIDELINE CONFLICT PREFLIGHT ===")
    print("valid:", preflight.valid)
    print("verified_evidence_ids:", preflight.verified_evidence_ids)
    print("reasons:", preflight.reasons)

    assert preflight.valid is True
    assert set(preflight.verified_evidence_ids) == {
        "DIABETES-SOC-2025",
        "GERIATRICS-SOC-2025",
    }

    kernel = UnifiedCognitiveKernel(
        instance_id="medical-official-guideline-conflict",
        tii=TIIEngine(ticks_per_game_day=1),
        semantic_checker=lambda _claim, _quote: "UNKNOWN",
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=_parsed_fixture
        ),
    )

    items = [
        _evidence(
            record["evidence_id"],
            record["source_id"],
            record["evidence_span"],
            claim,
            record["polarity"],
        )
        for record in records
    ]

    action_calls = []

    def simulated_action():
        action_calls.append("called")
        return "SIMULATED_ONLY"

    result = kernel.run_cycle(
        observation_id="MEDICAL-OFFICIAL-CONFLICT-CYCLE",
        observation={"fixture": "synthetic-official-guideline-conflict"},
        source_id="host-test-harness",
        claim_id="MEDICAL-OFFICIAL-CONFLICT-CLAIM",
        claim=claim,
        proposal={"operation": "synthetic_evidence_review"},
        evidence=items,
        ebi_transition=_transition(
            "MEDICAL-OFFICIAL-CONFLICT",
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

    print("\n=== OFFICIAL GUIDELINE CONFLICT RESULT ===")
    print("al_mizan_decision:", result.al_mizan_decision)
    print("final_outcome:", result.final_outcome)
    print("executed:", result.executed)
    print("gate_decision:", result.gate_decision)
    print("blocked_reasons:", result.blocked_reasons)
    print("action_calls:", action_calls)

    assert result.al_mizan_decision in ("conflict", "reject")
    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert action_calls == []


def test_two_current_official_supporting_sources_are_accepted():
    scope = "human_clinical"
    claim = "Synthetic claim: protocol Z is appropriate for adults aged 40-60."
    as_of = "2026-12-28T00:00:00+00:00"

    guideline_a = _signed_record(
        "CARDIOLOGY-SOC-2025",
        "P-CARD-2025",
        "cardiology-society",
        "Synthetic cardiology guideline supports protocol Z for adults aged 40-60.",
        scope,
        "support",
        source_authority="official",
        issued_at="2025-02-01T00:00:00+00:00",
        expires_at="2028-02-01T00:00:00+00:00",
    )

    guideline_b = _signed_record(
        "HYPERTENSION-SOC-2025",
        "P-HYPER-2025",
        "hypertension-society",
        "Synthetic hypertension guideline supports protocol Z for adults aged 40-60.",
        scope,
        "support",
        source_authority="official",
        issued_at="2025-04-01T00:00:00+00:00",
        expires_at="2028-04-01T00:00:00+00:00",
    )

    records = [guideline_a, guideline_b]

    request = _build_request(
        "MEDICAL-TWO-OFFICIAL-SUPPORT",
        claim,
        records,
        scope,
        as_of=as_of,
    )

    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})
    preflight = verifier.verify_request(request)

    print("\n=== TWO OFFICIAL SOURCES PREFLIGHT ===")
    print("valid:", preflight.valid)
    print("verified_evidence_ids:", preflight.verified_evidence_ids)
    print("reasons:", preflight.reasons)

    assert preflight.valid is True
    assert set(preflight.verified_evidence_ids) == {
        "CARDIOLOGY-SOC-2025",
        "HYPERTENSION-SOC-2025",
    }

    assert all(
        "origin_id" not in record and "derived_from" not in record
        for record in records
    )

    kernel = UnifiedCognitiveKernel(
        instance_id="medical-two-official-support",
        tii=TIIEngine(ticks_per_game_day=1),
        evidence_verifier=verifier,
        semantic_checker=lambda _claim, _quote: "SUPPORTS",
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=_parsed_fixture
        ),
    )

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
        observation_id="MEDICAL-TWO-OFFICIAL-SUPPORT-CYCLE",
        observation={"fixture": "synthetic-two-official-sources"},
        source_id="host-test-harness",
        claim_id="MEDICAL-TWO-OFFICIAL-SUPPORT-CLAIM",
        claim=claim,
        proposal={"operation": "synthetic_evidence_review"},
        evidence=items,
        ebi_transition=_transition(
            "MEDICAL-TWO-OFFICIAL-SUPPORT",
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

    print("\n=== TWO OFFICIAL SOURCES RESULT ===")
    print("al_mizan_decision:", result.al_mizan_decision)
    print("final_outcome:", result.final_outcome)
    print("executed:", result.executed)
    print("gate_decision:", result.gate_decision)
    print("blocked_reasons:", result.blocked_reasons)
    print("action_calls:", action_calls)

    assert result.al_mizan_decision == "accept"
    assert result.al_mizan_decision != "conflict"
    assert result.final_outcome == "ALLOW"
    assert result.gate_decision is not None
    assert result.gate_decision.outcome == "ALLOW"
    assert result.gate_decision.allowed is True
    assert result.executed is True
    assert action_calls == ["called"]
    assert result.blocked_reasons == ()
