import json
import base64
from hashlib import sha256

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from burhan_mcp.local_evidence_verifier import (
    ManifestVerificationError,
    canonical_manifest_payload,
    verify_signed_manifest,
)


@pytest.fixture
def signed_case():
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    evidence = "A local test evidence record."
    manifest = {
        "schema_version": 1,
        "manifest_id": "manifest-test-001",
        "claim_id": "claim-project-status",
        "source_id": "local-test-key",
        "polarity": "support",
        "scope": ["project:BURHAN", "time:2026-12-23"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z",
        "issuer_key_id": "local-test-key",
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(manifest))
    ).decode("ascii")
    trusted = {"local-test-key": base64.b64encode(public_bytes).decode("ascii")}
    return manifest, evidence, trusted


def test_accepts_valid_local_ed25519_manifest(signed_case):
    manifest, evidence, trusted = signed_case
    result = verify_signed_manifest(manifest, evidence, trusted)
    assert result.valid is True
    assert result.source_authenticated is True
    assert result.content_verified is True
    assert result.reason == "verified"


def test_rejects_unknown_issuer_without_authenticating_source(signed_case):
    manifest, evidence, _ = signed_case
    result = verify_signed_manifest(manifest, evidence, {})
    assert result.valid is False
    assert result.source_authenticated is False
    assert result.content_verified is False
    assert result.reason == "issuer_key_not_trusted"


def test_detects_evidence_tampering_after_valid_signature(signed_case):
    manifest, _, trusted = signed_case
    result = verify_signed_manifest(manifest, "altered evidence", trusted)
    assert result.valid is False
    assert result.source_authenticated is True
    assert result.content_verified is False
    assert result.reason == "evidence_digest_mismatch"


def test_detects_manifest_metadata_tampering(signed_case):
    manifest, evidence, trusted = signed_case
    altered = dict(manifest, claim_id="attacker-controlled-claim")
    result = verify_signed_manifest(altered, evidence, trusted)
    assert result.valid is False
    assert result.source_authenticated is False
    assert result.reason == "invalid_signature"


def test_rejects_missing_scope_and_unknown_fields(signed_case):
    manifest, evidence, trusted = signed_case
    with pytest.raises(ManifestVerificationError, match="scope"):
        verify_signed_manifest(dict(manifest, scope=[]), evidence, trusted)
    with pytest.raises(ManifestVerificationError, match="unsupported"):
        verify_signed_manifest(dict(manifest, trusted=True), evidence, trusted)


def test_manifest_cannot_supply_its_own_trust_key(signed_case):
    manifest, evidence, trusted = signed_case
    forged = dict(manifest, public_key=trusted["local-test-key"])
    with pytest.raises(ManifestVerificationError, match="unsupported"):
        verify_signed_manifest(forged, evidence, trusted)


def test_schema_v2_signs_assumption_roots_and_verifies_them(signed_case):
    manifest, evidence, trusted = signed_case
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    v2 = dict(manifest)
    v2.update(schema_version=2, assumption_roots=["model-assumption-A", "dataset-version-B"])
    v2["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(v2))
    ).decode("ascii")
    trusted_v2 = {"local-test-key": base64.b64encode(public_bytes).decode("ascii")}
    result = verify_signed_manifest(v2, evidence, trusted_v2)
    assert result.valid is True
    assert result.schema_version == 2
    assert result.assumption_roots == ("model-assumption-A", "dataset-version-B")

    altered = dict(v2, assumption_roots=["different-assumption"])
    assert verify_signed_manifest(altered, evidence, trusted_v2).reason == "invalid_signature"


def test_schema_v1_cannot_smuggle_unsigned_assumption_roots(signed_case):
    manifest, evidence, trusted = signed_case
    forged = dict(manifest, assumption_roots=["unbound-root"])
    with pytest.raises(ManifestVerificationError, match="schema_version 1"):
        verify_signed_manifest(forged, evidence, trusted)



def test_schema_v3_binds_entity_identity_inside_signed_payload(signed_case, tmp_path):
    from burhan_mcp.local_evidence_verifier import load_trusted_public_keys

    _, evidence, _ = signed_case
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    manifest = {
        "schema_version": 3,
        "manifest_id": "manifest-v3-entity",
        "claim_id": "claim-v3",
        "source_id": "source-v3",
        "polarity": "support",
        "scope": ["project:BURHAN"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z",
        "issuer_key_id": "key-v3",
        "issuer_entity_id": "org-A",
        "assumption_roots": ["assumption-A"],
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(manifest))
    ).decode("ascii")
    path = tmp_path / "trust-v2.json"
    path.write_text(json.dumps({
        "schema_version": 2,
        "issuers": {"org-A": {"status": "active"}},
        "keys": {"key-v3": {
            "public_key": base64.b64encode(public_bytes).decode("ascii"),
            "issuer_entity_id": "org-A",
            "allowed_source_ids": ["source-v3"],
            "status": "active",
        }},
    }), encoding="utf-8")
    store = load_trusted_public_keys(path)
    result = verify_signed_manifest(manifest, evidence, store)
    assert result.valid is True
    assert result.issuer_entity_id == "org-A"
    assert result.schema_version == 3

    altered = dict(manifest, issuer_entity_id="org-B")
    assert verify_signed_manifest(altered, evidence, store).reason == "issuer_entity_mismatch"


def test_manifest_v3_rejects_revoked_issuer_or_key(signed_case, tmp_path):
    from burhan_mcp.local_evidence_verifier import load_trusted_public_keys

    _, evidence, _ = signed_case
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    manifest = {
        "schema_version": 3, "manifest_id": "revoked-v3", "claim_id": "claim-revoked",
        "source_id": "source-revoked", "polarity": "support", "scope": ["project:BURHAN"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z", "issuer_key_id": "key-revoked",
        "issuer_entity_id": "org-A", "assumption_roots": ["root-A"],
    }
    manifest["signature"] = base64.b64encode(private_key.sign(canonical_manifest_payload(manifest))).decode("ascii")
    path = tmp_path / "revoked.json"
    path.write_text(json.dumps({
        "schema_version": 2, "issuers": {"org-A": {"status": "revoked"}},
        "keys": {"key-revoked": {
            "public_key": base64.b64encode(public_bytes).decode("ascii"),
            "issuer_entity_id": "org-A", "allowed_source_ids": ["source-revoked"], "status": "active",
        }},
    }), encoding="utf-8")
    assert verify_signed_manifest(manifest, evidence, load_trusted_public_keys(path)).reason == "issuer_or_key_revoked"


def test_manifest_v3_rejects_key_revocation_and_unauthorized_source(signed_case, tmp_path):
    from burhan_mcp.local_evidence_verifier import load_trusted_public_keys

    _, evidence, _ = signed_case
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    manifest = {
        "schema_version": 3, "manifest_id": "key-revocation-v3", "claim_id": "claim-key-revoked",
        "source_id": "source-A", "polarity": "support", "scope": ["project:BURHAN"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-23T10:00:00Z", "issuer_key_id": "key-A",
        "issuer_entity_id": "org-A", "assumption_roots": ["root-A"],
    }
    manifest["signature"] = base64.b64encode(private_key.sign(canonical_manifest_payload(manifest))).decode("ascii")
    def write_store(name, *, key_status="active", sources=None):
        path = tmp_path / name
        path.write_text(json.dumps({
            "schema_version": 2, "issuers": {"org-A": {"status": "active"}},
            "keys": {"key-A": {
                "public_key": base64.b64encode(public_bytes).decode("ascii"),
                "issuer_entity_id": "org-A", "allowed_source_ids": sources or ["source-A"],
                "status": key_status,
            }},
        }), encoding="utf-8")
        return load_trusted_public_keys(path)
    assert verify_signed_manifest(manifest, evidence, write_store("revoked-key.json", key_status="revoked")).reason == "issuer_or_key_revoked"
    assert verify_signed_manifest(manifest, evidence, write_store("wrong-source.json", sources=["source-B"])).reason == "source_not_authorized"
