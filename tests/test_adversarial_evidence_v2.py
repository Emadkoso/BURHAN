from burhan.al_mizan import AlMizanGovernance, EvidenceDecision, EvidenceItem
from burhan_warrant.engine import SCHEMA_VERSION, evaluate_warrant
from burhan_warrant.evidence_attestation import (
    ATTESTATION_SCHEMA,
    HMACEvidenceRegistryVerifier,
    sign_evidence_registry_record,
)

ISSUER = "test-issuer"
KEY = "test-only-key-never-use-in-production"


def _record(**overrides):
    record = {
        "evidence_id": "E-1",
        "premise_id": "P-1",
        "source_id": "source-1",
        "evidence_span": "Host-verified test fixture.",
        "verified": True,
        "scope": ["adult:18-65"],
    }
    record.update(overrides)
    return sign_evidence_registry_record(
        record, issuer_key_id=ISSUER, signing_key=KEY
    )


def _request(record, *, binding=None, as_of=None):
    decision = {
        "target_relation": "descriptive",
        "target_scope": "adult:18-65",
        "error_cost": 0.5,
        "assumptions": [],
    }
    if binding is not None:
        decision["context_binding"] = binding
    if as_of is not None:
        decision["as_of"] = as_of
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": "REQ-1",
        "upstream_truth_status": "OK",
        "premises": [{
            "premise_id": "P-1",
            "source_id": "source-1",
            "evidence_span": "Host-verified test fixture.",
            "verified": True,
            "supports_relation": "descriptive",
            "scope": "adult:18-65",
            "link_status": "explicit",
        }],
        "decision": decision,
        "evidence_registry": [record],
        "available_tests": [],
    }


def test_legacy_v1_attestation_signature_remains_compatible():
    import hashlib
    import hmac
    import json

    record = {
        "evidence_id": "E-1",
        "premise_id": "P-1",
        "source_id": "source-1",
        "evidence_span": "Host-verified test fixture.",
        "verified": True,
        "issuer_key_id": ISSUER,
        "scope": ["adult:18-65"],
    }
    legacy_payload = {
        "schema": ATTESTATION_SCHEMA,
        "evidence_id": "E-1",
        "premise_id": "P-1",
        "source_id": "source-1",
        "evidence_span_sha256": hashlib.sha256(
            record["evidence_span"].encode("utf-8")
        ).hexdigest(),
        "verified": True,
        "issuer_key_id": ISSUER,
        "scope": ["adult:18-65"],
        "polarity": None,
        "source_authenticated": None,
        "content_verified": None,
    }
    canonical = json.dumps(
        legacy_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    record["signature"] = hmac.new(
        KEY.encode("utf-8"), canonical, hashlib.sha256
    ).hexdigest()
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(
        _request(record)
    )
    assert report.valid is True


def test_valid_hmac_cannot_be_replayed_across_transaction_context():
    original = {"transaction_id": "WIRE-100", "amount": 5000, "currency": "USD"}
    requested = {"transaction_id": "WIRE-999", "amount": 500000, "currency": "USD"}
    signed = _record(context_binding=original)
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(
        _request(signed, binding=requested)
    )
    assert report.valid is False
    assert "EVIDENCE_CONTEXT_BINDING_MISMATCH:E-1" in report.reasons


def test_matching_transaction_context_is_accepted():
    binding = {"transaction_id": "WIRE-100", "amount": 5000, "currency": "USD"}
    signed = _record(context_binding=binding)
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(
        _request(signed, binding=binding)
    )
    assert report.valid is True
    assert report.verified_evidence_ids == ("E-1",)


def test_expired_but_correctly_signed_evidence_is_rejected():
    signed = _record(expires_at="2026-11-01T00:00:00+00:00")
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(
        _request(signed, as_of="2026-12-15T00:00:00+00:00")
    )
    assert report.valid is False
    assert "EVIDENCE_EXPIRED:E-1" in report.reasons


def test_majority_three_to_one_does_not_override_contradiction():
    evidence = [
        EvidenceItem(f"OBS-{i}", f"obs-source-{i}", "observational improvement",
                     0.95, True, claim="claim", stance="support")
        for i in range(3)
    ]
    evidence.append(
        EvidenceItem("RCT-1", "rct-source", "randomized safety signal",
                     0.99, True, claim="claim", stance="contradict")
    )
    result = AlMizanGovernance().assess(evidence, claim="claim")
    assert result.decision is EvidenceDecision.CONFLICT
    assert result.reason == "eligible_verified_evidence_has_conflicting_stances"


def test_superseded_old_record_does_not_outvote_current_suspension():
    evidence = [
        EvidenceItem("OCT-1", "issuer", "approved in October", 0.99, True,
                     superseded=True, claim="product status", stance="support"),
        EvidenceItem("DEC-1", "issuer", "suspended; recheck required", 0.99, True,
                     claim="product status", stance="contradict"),
    ]
    result = AlMizanGovernance().assess(evidence, claim="product status")
    assert result.decision is EvidenceDecision.ABSTAIN
    assert result.eligible_count == 1
    assert result.selected is None


def test_validly_signed_wrong_scope_does_not_justify_target_scope():
    record = _record(scope=["adult:18-65"])
    request = _request(record)
    request["decision"]["target_scope"] = "pediatric:age-4"
    request["premises"][0]["scope"] = "adult:18-65"

    # The attestation is authentic; Warrant must still refuse the scope jump.
    attestation = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(request)
    assert attestation.valid is True
    warrant = evaluate_warrant(request)
    assert warrant["verdict"] != "JUSTIFIED"
