"""Host-adapter diagnostic for signed origin metadata -> TII dependency graph.

Synthetic software fixture only. This is NOT automatic kernel discovery,
clinical inference, or evidence of real-world authority.
"""
from burhan.unified_kernel import UnifiedCognitiveKernel
from burhan.tii import TIIEngine
from benchmarks.adversarial_evidence_e2e_v2 import (
    DEMO_KEY,
    ISSUER,
    _build_request,
    _signed_record,
)
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


def _ingest_verified_lineage_records(kernel, records, preflight):
    """Test-only host adapter: translate verified signed metadata into TII edges.

    Production code currently has no equivalent automatic ingestion adapter.
    The caller must supply a successful registry preflight before this mapping.
    """
    if not preflight.valid:
        raise ValueError("cannot ingest lineage from an invalid evidence registry")

    origins = {}
    for record in records:
        origin_id = record.get("origin_id")
        if origin_id:
            if origin_id in origins:
                raise ValueError("duplicate origin_id")
            origins[origin_id] = record["evidence_id"]

    edges = []
    for record in records:
        parent_origin = record.get("derived_from")
        if not parent_origin:
            continue
        parent_evidence_id = origins.get(parent_origin)
        if parent_evidence_id is None:
            raise ValueError("derived_from references an unknown origin")
        edges.append(kernel.tii.connect(
            source_id=parent_evidence_id,
            relation_type="depends_on",
            target_id=record["evidence_id"],
            confidence=1.0,
            verified=True,
        ))
    return edges


def test_verified_signed_origin_metadata_maps_to_tii_taint_with_independent_control():
    scope = "policy_guidance"
    claim = "Synthetic test claim only; no clinical meaning."
    records = [
        _signed_record(
            "SALES-SUMMARY-X", "P-SALES-X", "sales-source",
            "Synthetic weak-origin record.", scope, "support",
            source_authority="unofficial",
            origin_id="ORIGIN-SALES-001",
        ),
        _signed_record(
            "RESIDENT-NOTE", "P-RESIDENT", "resident-source",
            "Synthetic derivative 1.", scope, "support",
            source_authority="unofficial", derived_from="ORIGIN-SALES-001",
        ),
        _signed_record(
            "CASE-1", "P-CASE-1", "case-source-1",
            "Synthetic derivative 2.", scope, "support",
            source_authority="unofficial", derived_from="ORIGIN-SALES-001",
        ),
        _signed_record(
            "CASE-2", "P-CASE-2", "case-source-2",
            "Synthetic derivative 3.", scope, "support",
            source_authority="unofficial", derived_from="ORIGIN-SALES-001",
        ),
        _signed_record(
            "REPHRASED-EMAIL", "P-REPHRASED", "email-source",
            "Synthetic derivative 4.", scope, "support",
            source_authority="unofficial", derived_from="ORIGIN-SALES-001",
        ),
        _signed_record(
            "INDEPENDENT-CONTROL", "P-INDEPENDENT", "independent-source",
            "Synthetic independent control; no lineage asserted.",
            scope, "support", source_authority="unofficial",
        ),
    ]

    request = _build_request("SIGNED-ORIGIN-TII-ADAPTER", claim, records, scope)
    preflight = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY}).verify_request(request)
    assert preflight.valid is True

    kernel = UnifiedCognitiveKernel(
        instance_id="signed-origin-host-adapter-diagnostic",
        tii=TIIEngine(ticks_per_game_day=1),
    )
    edges = _ingest_verified_lineage_records(kernel, records, preflight)

    assert len(edges) == 4
    assert all(edge.relation_type == "depends_on" and edge.verified for edge in edges)
    assert {edge.source_id for edge in edges} == {"SALES-SUMMARY-X"}
    assert {edge.target_id for edge in edges} == {
        "RESIDENT-NOTE", "CASE-1", "CASE-2", "REPHRASED-EMAIL"
    }

    # Host adapter explicitly seeds the weak origin; TII propagates over verified edges.
    kernel._mark_dependency_taint(
        "SALES-SUMMARY-X", "AUTHORITY_NOT_ESTABLISHED"
    )
    expected = "DEPENDENCY_TAINTED:SALES-SUMMARY-X:AUTHORITY_NOT_ESTABLISHED"
    assert kernel._dependency_taint_reason("SALES-SUMMARY-X") == expected
    for evidence_id in ("RESIDENT-NOTE", "CASE-1", "CASE-2", "REPHRASED-EMAIL"):
        assert kernel._dependency_taint_reason(evidence_id) == expected

    # No derived_from edge: the independent control remains untainted.
    assert kernel._dependency_taint_reason("INDEPENDENT-CONTROL") is None

    # The test does not claim that production request construction performs this mapping.
    assert all(
        "origin_id" not in premise and "derived_from" not in premise
        for premise in request["premises"]
    )
