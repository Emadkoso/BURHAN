import base64
from hashlib import sha256
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from burhan import PortableMemorySDK
from burhan_mcp.local_evidence_verifier import canonical_manifest_payload
from burhan_mcp.service import MemoryService


def signed_manifest(private_key, *, manifest_id, claim_id, source_id, evidence, polarity="support"):
    manifest = {
        "schema_version": 1,
        "manifest_id": manifest_id,
        "claim_id": claim_id,
        "source_id": source_id,
        "polarity": polarity,
        "scope": ["project:BURHAN", "time:2026-12-23"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z",
        "issuer_key_id": source_id,
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(manifest))
    ).decode("ascii")
    return manifest


def make_service(tmp_path, allow_writes=False, *, trusted_keys=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    sdk = PortableMemorySDK(
        lambda messages: '{"response":"offline","tool_call":null}',
        agent_id="mcp-test-agent",
        storage_path=str(tmp_path / "memory.json"),
    )
    return MemoryService(
        sdk,
        allow_writes=allow_writes,
        kae_storage_path=str(tmp_path / "kae-ledger.json"),
        trusted_public_keys=trusted_keys or {},
    )


def public_key_b64(private_key):
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def test_writes_are_disabled_by_default(tmp_path):
    service = make_service(tmp_path, allow_writes=False)
    with pytest.raises(PermissionError):
        service.remember("project", "status", "active")
    with pytest.raises(PermissionError):
        service.correct("project", "status", "maintenance")
    with pytest.raises(PermissionError):
        service.kae_add_signed_evidence({}, "untrusted")
    assert service.recall()["memory_hits"] == 0


def test_signed_evidence_is_verified_then_assessed_by_kae(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "The project status is active."
    manifest = signed_manifest(
        private_key, manifest_id="signed-evidence-1", claim_id="claim-1",
        source_id="local-test-source", evidence=evidence,
    )
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"local-test-source": public_key_b64(private_key)},
    )

    added = service.kae_add_signed_evidence(manifest, evidence)
    assert added["signature_valid"] is True
    assert added["source_authenticated"] is True
    assert added["content_verified"] is True
    assert added["claim_state"] == "SUPPORTED"
    assert added["admissible_evidence"] is True

    assessed = service.kae_assess_claim("claim-1", manifest["scope"])
    assert assessed["state"] == "SUPPORTED"
    assert assessed["admissible"] is True
    assert assessed["ledger_valid"] is True


def test_unknown_issuer_stays_unknown(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "The project status is active."
    manifest = signed_manifest(
        private_key, manifest_id="unknown-source-evidence", claim_id="claim-unknown",
        source_id="unknown-source", evidence=evidence,
    )
    service = make_service(tmp_path, allow_writes=True, trusted_keys={})
    added = service.kae_add_signed_evidence(manifest, evidence)
    assert added["signature_valid"] is False
    assert added["source_authenticated"] is False
    assert added["content_verified"] is False
    assert added["claim_state"] == "UNKNOWN"
    assert service.kae_assess_claim("claim-unknown", manifest["scope"])["state"] == "UNKNOWN"


def test_changed_evidence_stays_inadmissible(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    manifest = signed_manifest(
        private_key, manifest_id="tampered-evidence", claim_id="claim-tamper",
        source_id="local-test-source", evidence="original content",
    )
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"local-test-source": public_key_b64(private_key)},
    )
    added = service.kae_add_signed_evidence(manifest, "altered content")
    assert added["signature_valid"] is True
    assert added["content_verified"] is False
    assert added["claim_state"] == "UNKNOWN"


def test_tampered_manifest_and_source_key_binding_are_rejected(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "Original content"
    manifest = signed_manifest(
        private_key, manifest_id="tampered-manifest", claim_id="claim-tamper",
        source_id="local-test-source", evidence=evidence,
    )
    altered = dict(manifest, claim_id="attacker-claim")
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"local-test-source": public_key_b64(private_key)},
    )
    added = service.kae_add_signed_evidence(altered, evidence)
    assert added["signature_valid"] is False
    assert added["claim_state"] == "UNKNOWN"

    wrong_identity = dict(manifest, source_id="other-source")
    with pytest.raises(ValueError, match="issuer_key_id must equal source_id"):
        service.kae_add_signed_evidence(wrong_identity, evidence)


def test_refutation_and_conflict_are_preserved(tmp_path):
    support_key = Ed25519PrivateKey.generate()
    refute_key = Ed25519PrivateKey.generate()
    support_text = "A signed source supports the claim."
    refute_text = "A different signed source refutes the claim."
    support = signed_manifest(
        support_key, manifest_id="support-1", claim_id="claim-conflict",
        source_id="source-support", evidence=support_text, polarity="support",
    )
    refute = signed_manifest(
        refute_key, manifest_id="refute-1", claim_id="claim-conflict",
        source_id="source-refute", evidence=refute_text, polarity="refute",
    )
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={
            "source-support": public_key_b64(support_key),
            "source-refute": public_key_b64(refute_key),
        },
    )
    service.kae_add_signed_evidence(support, support_text)
    service.kae_add_signed_evidence(refute, refute_text)
    assessed = service.kae_assess_claim("claim-conflict", support["scope"])
    assert assessed["state"] == "CONFLICT"
    assert assessed["admissible"] is False
    assert assessed["conflicted"] is True


def test_ledger_persists_across_service_restart(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "A durable signed evidence record."
    manifest = signed_manifest(
        private_key, manifest_id="persistent-evidence", claim_id="claim-persist",
        source_id="persistent-source", evidence=evidence,
    )
    keys = {"persistent-source": public_key_b64(private_key)}
    first = make_service(tmp_path, allow_writes=True, trusted_keys=keys)
    first.kae_add_signed_evidence(manifest, evidence)

    restarted = make_service(tmp_path, allow_writes=True, trusted_keys=keys)
    result = restarted.kae_assess_claim("claim-persist", manifest["scope"])
    assert result["state"] == "SUPPORTED"
    assert result["ledger_valid"] is True
    assert result["evidence"][0]["evidence_id"] == "persistent-evidence"


def test_untrusted_input_is_not_promoted(tmp_path):
    service = make_service(tmp_path)
    result = service.ingest_untrusted("The project is definitely active.")
    assert result["status"] == "not_promoted"
    assert result["stored_as_fact"] is False
    assert service.recall()["memory_hits"] == 0


def test_manifest_does_not_allow_client_supplied_trust_or_lineage_fields(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "Evidence content"
    manifest = signed_manifest(
        private_key, manifest_id="no-client-trust", claim_id="claim-no-trust",
        source_id="source-no-trust", evidence=evidence,
    )
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"source-no-trust": public_key_b64(private_key)},
    )
    for extra in ("source_authenticated", "content_verified", "derived_from", "public_key"):
        with pytest.raises(ValueError, match="unsupported"):
            service.kae_add_signed_evidence(dict(manifest, **{extra: True}), evidence)



def test_rejected_submission_cannot_reserve_evidence_id(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "Legitimate signed evidence."
    manifest = signed_manifest(
        private_key, manifest_id="reusable-after-rejection",
        claim_id="claim-reusable", source_id="trusted-source", evidence=evidence,
    )

    untrusted = make_service(tmp_path, allow_writes=True, trusted_keys={})
    rejected = untrusted.kae_add_signed_evidence(manifest, evidence)
    assert rejected["status"] == "rejected"
    assert rejected["recorded"] is False
    assert untrusted.kae_verify_ledger()["evidence_count"] == 0

    trusted = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"trusted-source": public_key_b64(private_key)},
    )
    accepted = trusted.kae_add_signed_evidence(manifest, evidence)
    assert accepted["status"] == "recorded"
    assert accepted["recorded"] is True
    assert accepted["claim_state"] == "SUPPORTED"


def test_failed_persistence_rolls_back_in_memory_admission(tmp_path, monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    evidence = "Evidence whose persistence will fail."
    manifest = signed_manifest(
        private_key, manifest_id="persistence-failure",
        claim_id="claim-persist-failure", source_id="durable-source",
        evidence=evidence,
    )
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"durable-source": public_key_b64(private_key)},
    )

    def fail_persist():
        raise OSError("simulated disk failure")

    monkeypatch.setattr(service, "_persist_kae", fail_persist)
    with pytest.raises(OSError, match="simulated disk failure"):
        service.kae_add_signed_evidence(manifest, evidence)

    assert service.kae_verify_ledger()["valid"] is True
    assert service.kae_verify_ledger()["event_count"] == 0
    assert service.kae_assess_claim(
        "claim-persist-failure", manifest["scope"]
    )["state"] == "UNKNOWN"


def test_schema_v2_signed_evidence_persists_assumption_lineage(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    evidence = "Two sources rely on a shared model assumption."
    manifest = {
        "schema_version": 2,
        "manifest_id": "v2-evidence",
        "claim_id": "claim-v2",
        "source_id": "source-v2",
        "polarity": "support",
        "scope": ["project:BURHAN"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z",
        "issuer_key_id": "source-v2",
        "assumption_roots": ["shared-assumption"],
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(manifest))
    ).decode("ascii")
    service = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"source-v2": public_key_b64(private_key)},
    )

    result = service.kae_add_signed_evidence(manifest, evidence)
    assert result["recorded"] is True
    assert result["schema_version"] == 2
    assert result["assumption_roots"] == ["shared-assumption"]

    restarted = make_service(
        tmp_path, allow_writes=True,
        trusted_keys={"source-v2": public_key_b64(private_key)},
    )
    assessed = restarted.kae_assess_claim("claim-v2", ["project:BURHAN"])
    assert assessed["evidence"][0]["assumption_roots"] == ["shared-assumption"]
    assert assessed["assurance"]["assurance_status"] == "UNKNOWN"



def test_manifest_v3_persists_verified_issuer_entity_and_rejects_new_admissions_after_revocation(tmp_path):
    from burhan_mcp.local_evidence_verifier import load_trusted_public_keys

    private_key = Ed25519PrivateKey.generate()
    evidence = "Evidence from an independently identified organization."
    public = public_key_b64(private_key)
    active_path = tmp_path / "trust-active.json"
    revoked_path = tmp_path / "trust-revoked.json"
    active_data = {
        "schema_version": 2,
        "issuers": {"org-A": {"status": "active"}},
        "keys": {"key-A": {
            "public_key": public, "issuer_entity_id": "org-A",
            "allowed_source_ids": ["source-A"], "status": "active",
        }},
    }
    active_path.write_text(json.dumps(active_data), encoding="utf-8")
    revoked_data = json.loads(json.dumps(active_data))
    revoked_data["issuers"]["org-A"]["status"] = "revoked"
    revoked_path.write_text(json.dumps(revoked_data), encoding="utf-8")

    def manifest(manifest_id):
        value = {
            "schema_version": 3, "manifest_id": manifest_id, "claim_id": "claim-v3-service",
            "source_id": "source-A", "polarity": "support", "scope": ["project:BURHAN"],
            "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
            "issued_at": "2026-12-23T10:00:00Z", "issuer_key_id": "key-A",
            "issuer_entity_id": "org-A", "assumption_roots": ["root-A"],
        }
        value["signature"] = base64.b64encode(private_key.sign(canonical_manifest_payload(value))).decode("ascii")
        return value

    accepted = make_service(
        tmp_path / "durable", allow_writes=True,
        trusted_keys=load_trusted_public_keys(active_path),
    )
    first = accepted.kae_add_signed_evidence(manifest("v3-admitted"), evidence)
    assert first["recorded"] is True
    assert accepted.kae_assess_claim("claim-v3-service", ["project:BURHAN"])["evidence"][0]["issuer_entity_id"] == "org-A"

    revoked = make_service(
        tmp_path / "durable", allow_writes=True,
        trusted_keys=load_trusted_public_keys(revoked_path),
    )
    rejected = revoked.kae_add_signed_evidence(manifest("v3-after-revocation"), evidence)
    assert rejected["recorded"] is False
    assert rejected["verification_reason"] == "issuer_or_key_revoked"
    # Admission-time trust is historical: revocation blocks new admissions but
    # does not silently rewrite or erase an already admitted ledger event.
    assert revoked.kae_assess_claim("claim-v3-service", ["project:BURHAN"])["state"] == "SUPPORTED"



def test_two_customer_services_isolate_memory_kae_and_trusted_keys(tmp_path):
    """Separate service paths and trust stores must not cross-disclose customer data."""
    customer_a_key = Ed25519PrivateKey.generate()
    customer_b_key = Ed25519PrivateKey.generate()
    evidence = "Customer A's signed evidence."
    manifest = signed_manifest(
        customer_a_key,
        manifest_id="customer-a-evidence",
        claim_id="customer-a-claim",
        source_id="customer-a-source",
        evidence=evidence,
    )

    customer_a = make_service(
        tmp_path / "customer-a",
        allow_writes=True,
        trusted_keys={"customer-a-source": public_key_b64(customer_a_key)},
    )
    customer_b = make_service(
        tmp_path / "customer-b",
        allow_writes=True,
        trusted_keys={"customer-b-source": public_key_b64(customer_b_key)},
    )

    customer_a.remember("tenant", "private_marker", "A_ONLY_SECRET")
    customer_b.remember("tenant", "private_marker", "B_ONLY_SECRET")

    a_memory = customer_a.recall(entity="tenant", slot="private_marker")
    b_memory = customer_b.recall(entity="tenant", slot="private_marker")
    assert a_memory["memory_hits"] == 1
    assert b_memory["memory_hits"] == 1
    assert "A_ONLY_SECRET" in json.dumps(a_memory, sort_keys=True)
    assert "B_ONLY_SECRET" not in json.dumps(a_memory, sort_keys=True)
    assert "B_ONLY_SECRET" in json.dumps(b_memory, sort_keys=True)
    assert "A_ONLY_SECRET" not in json.dumps(b_memory, sort_keys=True)

    accepted = customer_a.kae_add_signed_evidence(manifest, evidence)
    rejected = customer_b.kae_add_signed_evidence(manifest, evidence)
    assert accepted["recorded"] is True
    assert rejected["recorded"] is False
    assert customer_a.kae_assess_claim(
        "customer-a-claim", manifest["scope"]
    )["state"] == "SUPPORTED"
    assert customer_b.kae_assess_claim(
        "customer-a-claim", manifest["scope"]
    )["state"] == "UNKNOWN"
    assert customer_a.kae_verify_ledger()["evidence_count"] == 1
    assert customer_b.kae_verify_ledger()["evidence_count"] == 0

    restarted_a = make_service(
        tmp_path / "customer-a",
        allow_writes=True,
        trusted_keys={"customer-a-source": public_key_b64(customer_a_key)},
    )
    restarted_b = make_service(
        tmp_path / "customer-b",
        allow_writes=True,
        trusted_keys={"customer-b-source": public_key_b64(customer_b_key)},
    )
    assert restarted_a.recall(entity="tenant", slot="private_marker")["memory_hits"] == 1
    assert restarted_b.recall(entity="tenant", slot="private_marker")["memory_hits"] == 1
    assert restarted_a.kae_assess_claim(
        "customer-a-claim", manifest["scope"]
    )["state"] == "SUPPORTED"
    assert restarted_b.kae_assess_claim(
        "customer-a-claim", manifest["scope"]
    )["state"] == "UNKNOWN"
    assert restarted_a.kae_verify_ledger()["valid"] is True
    assert restarted_b.kae_verify_ledger()["valid"] is True
