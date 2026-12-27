"""Tests for verified evidence-lineage ingestion into TII.

Synthetic software fixtures only; no clinical inference.
"""
import pytest

from burhan.unified_kernel import UnifiedCognitiveKernel
from burhan.tii import TIIEngine
from burhan.evidence_lineage import ingest_verified_evidence_lineage
from benchmarks.adversarial_evidence_e2e_v2 import (
    DEMO_KEY, ISSUER, _build_request, _signed_record,
)
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


def _fixture():
    scope = "policy_guidance"
    claim = "Synthetic software test claim."
    records = [
        _signed_record(
            "ROOT", "P-ROOT", "sales-source", "Synthetic root.",
            scope, "support", origin_id="ORIGIN-ROOT",
            source_authority="unofficial",
        ),
        _signed_record(
            "DERIVED-A", "P-A", "note-source", "Synthetic derivative A.",
            scope, "support", derived_from="ORIGIN-ROOT",
        ),
        _signed_record(
            "DERIVED-B", "P-B", "case-source", "Synthetic derivative B.",
            scope, "support", derived_from="ORIGIN-ROOT",
        ),
        _signed_record(
            "INDEPENDENT", "P-I", "independent-source", "Synthetic control.",
            scope, "support",
        ),
    ]
    request = _build_request("LINEAGE-INGESTION-TEST", claim, records, scope)
    report = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY}).verify_request(request)
    return records, report


def _kernel():
    return UnifiedCognitiveKernel(
        instance_id="verified-lineage-ingestion-test",
        tii=TIIEngine(ticks_per_game_day=1),
    )


def test_verified_lineage_ingestion_creates_edges_and_propagates_host_taint():
    records, report = _fixture()
    assert report.valid is True
    kernel = _kernel()

    result = ingest_verified_evidence_lineage(
        kernel, records, report,
        taint_origins={"ORIGIN-ROOT": "HOST_POLICY_UNOFFICIAL_ORIGIN"},
    )

    assert len(result.edges) == 2
    assert result.origin_to_evidence == {"ORIGIN-ROOT": "ROOT"}
    expected = "DEPENDENCY_TAINTED:ROOT:HOST_POLICY_UNOFFICIAL_ORIGIN"
    assert kernel._dependency_taint_reason("ROOT") == expected
    assert kernel._dependency_taint_reason("DERIVED-A") == expected
    assert kernel._dependency_taint_reason("DERIVED-B") == expected
    assert kernel._dependency_taint_reason("INDEPENDENT") is None
    assert result.tainted_origins == ("ORIGIN-ROOT",)


def test_invalid_signature_is_rejected_before_tii_mutation():
    records, report = _fixture()
    from dataclasses import replace
    invalid_report = replace(report, valid=False)
    kernel = _kernel()

    with pytest.raises(ValueError, match="verification must succeed"):
        ingest_verified_evidence_lineage(kernel, records, invalid_report)

    assert not kernel.tii.relationships


def test_unknown_parent_and_duplicate_origin_are_rejected_before_mutation():
    records, report = _fixture()
    kernel = _kernel()
    bad_parent = [dict(item) for item in records]
    bad_parent[1]["derived_from"] = "MISSING-ORIGIN"
    with pytest.raises(ValueError, match="unknown origin"):
        ingest_verified_evidence_lineage(kernel, bad_parent, report)
    assert not kernel.tii.relationships

    duplicate = [dict(item) for item in records]
    duplicate[3]["origin_id"] = "ORIGIN-ROOT"
    with pytest.raises(ValueError, match="duplicate origin_id"):
        ingest_verified_evidence_lineage(kernel, duplicate, report)
    assert not kernel.tii.relationships


def test_cycle_is_rejected_before_tii_mutation():
    records, report = _fixture()
    cyclic = [dict(item) for item in records]
    cyclic[1]["origin_id"] = "ORIGIN-A"
    cyclic[0]["derived_from"] = "ORIGIN-A"
    kernel = _kernel()

    with pytest.raises(ValueError, match="cyclic"):
        ingest_verified_evidence_lineage(kernel, cyclic, report)

    assert not kernel.tii.relationships
