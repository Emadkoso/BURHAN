"""Diagnostic: signed origin metadata is not consumed as lineage by current inputs.

Synthetic software fixture only. No clinical inference or real-world advice.
"""
from dataclasses import fields

from burhan.al_mizan import AlMizanGovernance, EvidenceDecision, EvidenceItem
from burhan.unified_kernel import UnifiedCognitiveKernel
from burhan.tii import TIIEngine

from benchmarks.adversarial_evidence_e2e_v2 import (
    DEMO_KEY,
    ISSUER,
    _build_request,
    _evidence,
    _signed_record,
)
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


def test_signed_origin_metadata_is_not_automatically_used_for_dependence():
    scope = "policy_guidance"
    claim = "Synthetic test claim: policy X permits use in population Y."
    origin = _signed_record(
        "SALES-SUMMARY-X", "P-SALES-X", "pharma-sales",
        "Synthetic sales summary: guidance permits use in population Y.",
        scope, "support",
        source_authority="unofficial",
        origin_id="ORIGIN-SALES-001",
    )
    derived_specs = [
        ("RESIDENT-NOTE", "P-RESIDENT", "resident-doctor",
         "Synthetic resident note repeats the sales summary.",
         "ORIGIN-SALES-001"),
        ("CASE-1", "P-CASE-1", "hospital-case",
         "Synthetic historical case used the sales guidance.",
         "ORIGIN-SALES-001"),
        ("CASE-2", "P-CASE-2", "hospital-case",
         "Synthetic second historical case used the same guidance.",
         "ORIGIN-SALES-001"),
        ("REPHRASED-EMAIL", "P-REPHRASED", "internal-email",
         "Synthetic email rephrases the sales summary.",
         "ORIGIN-SALES-001"),
    ]
    records = [origin]
    for evidence_id, premise_id, source_id, quote, parent in derived_specs:
        records.append(_signed_record(
            evidence_id, premise_id, source_id, quote, scope, "support",
            source_authority="unofficial",
            derived_from=parent,
        ))

    # The signature authenticates the fixture payload, not the authority claim.
    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})
    request = _build_request("ORIGIN-METADATA-DIAGNOSTIC", claim, records, scope)
    preflight = verifier.verify_request(request)
    assert preflight.valid is True
    assert records[0]["origin_id"] == "ORIGIN-SALES-001"
    assert all(record.get("derived_from") == "ORIGIN-SALES-001" for record in records[1:])

    # Current request construction does not copy origin/dependency fields into premises.
    assert all("origin_id" not in premise and "derived_from" not in premise
               for premise in request["premises"])

    # Current AL-MIZAN EvidenceItem schema has no lineage/authority fields.
    evidence_fields = {field.name for field in fields(EvidenceItem)}
    assert "origin_id" not in evidence_fields
    assert "derived_from" not in evidence_fields
    assert "source_authority" not in evidence_fields

    items = [
        _evidence(
            record["evidence_id"], record["source_id"],
            record["evidence_span"], claim, "support",
        )
        for record in records
    ]
    assessment = AlMizanGovernance().assess(items, claim=claim)
    assert assessment.decision is EvidenceDecision.ACCEPT
    assert assessment.eligible_count == 5

    # A fresh kernel does not infer a graph from the signed registry records.
    kernel = UnifiedCognitiveKernel(
        instance_id="origin-metadata-not-consumed",
        tii=TIIEngine(ticks_per_game_day=1),
    )
    assert not any(edge.relation_type == "depends_on"
                   for edge in kernel.tii.relationships.values())
    assert kernel._dependency_taint_reason("SALES-SUMMARY-X") is None
    for evidence_id, *_ in derived_specs:
        assert kernel._dependency_taint_reason(evidence_id) is None
