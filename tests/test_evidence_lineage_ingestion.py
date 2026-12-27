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
    verifier = HMACEvidenceRegistryVerifier({ISSUER: DEMO_KEY})
    return request, verifier


def _kernel():
    return UnifiedCognitiveKernel(
        instance_id="verified-lineage-ingestion-test",
        tii=TIIEngine(ticks_per_game_day=1),
    )


def test_verified_lineage_ingestion_creates_edges_and_propagates_host_taint():
    request, verifier = _fixture()
    kernel = _kernel()

    result = ingest_verified_evidence_lineage(
        kernel, request, verifier,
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


def test_lineage_metadata_tampering_is_rejected_before_tii_mutation():
    for field_name, record_index, altered_value in (
        ("derived_from", 1, "ALTERED-PARENT"),
        ("origin_id", 0, "ALTERED-ORIGIN"),
    ):
        request, verifier = _fixture()
        request["evidence_registry"][record_index][field_name] = altered_value
        kernel = _kernel()

        with pytest.raises(ValueError, match="verification failed"):
            ingest_verified_evidence_lineage(kernel, request, verifier)

        assert not kernel.tii.relationships


def test_unknown_parent_and_duplicate_origin_are_rejected_before_mutation():
    request, verifier = _fixture()
    unknown_request = {
        **request,
        "evidence_registry": [dict(item) for item in request["evidence_registry"]],
    }
    unknown_request["evidence_registry"][1] = _signed_record(
        "DERIVED-A", "P-A", "note-source", "Synthetic derivative A.",
        "policy_guidance", "support", derived_from="MISSING-ORIGIN",
    )
    kernel = _kernel()
    with pytest.raises(ValueError, match="unknown origin"):
        ingest_verified_evidence_lineage(kernel, unknown_request, verifier)
    assert not kernel.tii.relationships

    duplicate_request = {
        **request,
        "evidence_registry": [dict(item) for item in request["evidence_registry"]],
    }
    duplicate_request["evidence_registry"][3] = _signed_record(
        "INDEPENDENT", "P-I", "independent-source", "Synthetic control.",
        "policy_guidance", "support", origin_id="ORIGIN-ROOT",
    )
    with pytest.raises(ValueError, match="duplicate origin_id"):
        ingest_verified_evidence_lineage(kernel, duplicate_request, verifier)
    assert not kernel.tii.relationships


def test_cycle_is_rejected_before_tii_mutation():
    request, verifier = _fixture()
    cyclic_request = {
        **request,
        "evidence_registry": [dict(item) for item in request["evidence_registry"]],
    }
    cyclic_request["evidence_registry"][1] = _signed_record(
        "DERIVED-A", "P-A", "note-source", "Synthetic derivative A.",
        "policy_guidance", "support",
        origin_id="ORIGIN-A", derived_from="ORIGIN-ROOT",
    )
    cyclic_request["evidence_registry"][0] = _signed_record(
        "ROOT", "P-ROOT", "sales-source", "Synthetic root.",
        "policy_guidance", "support",
        origin_id="ORIGIN-ROOT", derived_from="ORIGIN-A",
    )
    kernel = _kernel()

    with pytest.raises(ValueError, match="cyclic"):
        ingest_verified_evidence_lineage(kernel, cyclic_request, verifier)

    assert not kernel.tii.relationships


def test_taint_reason_must_be_host_supplied_and_origin_must_be_verified():
    request, verifier = _fixture()
    kernel = _kernel()

    with pytest.raises(ValueError, match="not a verified origin_id"):
        ingest_verified_evidence_lineage(
            kernel, request, verifier,
            taint_origins={"NOT-AN-ORIGIN": "HOST_REASON"},
        )
    assert not kernel.tii.relationships

    with pytest.raises(ValueError, match="non-empty text"):
        ingest_verified_evidence_lineage(
            kernel, request, verifier,
            taint_origins={"ORIGIN-ROOT": ""},
        )
    assert not kernel.tii.relationships
