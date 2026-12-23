import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from burhan_mcp.local_evidence_verifier import ManifestVerificationError, load_trusted_public_keys


def test_missing_trust_store_is_empty(tmp_path):
    assert load_trusted_public_keys(tmp_path / "missing.json") == {}


def test_loads_host_configured_public_keys(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    path = tmp_path / "trusted.json"
    path.write_text(json.dumps({"local-source": base64.b64encode(raw).decode("ascii")}), encoding="utf-8")
    assert load_trusted_public_keys(path)["local-source"] == base64.b64encode(raw).decode("ascii")


def test_malformed_trust_store_fails_closed(tmp_path):
    path = tmp_path / "trusted.json"
    path.write_text('{"source": "not-base64!"}', encoding="utf-8")
    with pytest.raises(ManifestVerificationError):
        load_trusted_public_keys(path)



def _trust_store(private_keys, *, issuer_status="active", key_statuses=None):
    issuers = {"org-A": {"status": issuer_status}}
    keys = {}
    key_statuses = key_statuses or {}
    for key_id, private_key in private_keys.items():
        raw = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        keys[key_id] = {
            "public_key": base64.b64encode(raw).decode("ascii"),
            "issuer_entity_id": "org-A",
            "allowed_source_ids": [f"source-{key_id}"],
            "status": key_statuses.get(key_id, "active"),
        }
    return {"schema_version": 2, "issuers": issuers, "keys": keys}


def test_loads_strict_trust_store_v2(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    path = tmp_path / "trust-v2.json"
    path.write_text(json.dumps(_trust_store({"key-A": private_key})), encoding="utf-8")
    store = load_trusted_public_keys(path)
    assert store.issuers == {"org-A": "active"}
    assert store.keys["key-A"]["issuer_entity_id"] == "org-A"
    assert store.keys["key-A"]["allowed_source_ids"] == frozenset({"source-key-A"})


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(extra=True),
    lambda d: d["issuers"].update({"*": {"status": "active"}}),
    lambda d: d["keys"]["key-A"].update(allowed_source_ids=[" source-A"]),
    lambda d: d["keys"]["key-A"].update(issuer_entity_id="unknown-org"),
    lambda d: d["keys"]["key-A"].update(status="disabled"),
])
def test_trust_store_v2_rejects_ambiguous_or_invalid_entries(tmp_path, mutate):
    private_key = Ed25519PrivateKey.generate()
    data = _trust_store({"key-A": private_key})
    mutate(data)
    path = tmp_path / "invalid-trust.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestVerificationError):
        load_trusted_public_keys(path)


def test_trust_store_rejects_duplicate_public_key_bytes_across_key_ids(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    data = _trust_store({"key-A": private_key, "key-B": private_key})
    path = tmp_path / "duplicate-key.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestVerificationError, match="unique"):
        load_trusted_public_keys(path)


def test_legacy_trust_store_rejects_duplicate_public_key_bytes(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    encoded = base64.b64encode(raw).decode("ascii")
    path = tmp_path / "duplicate-legacy.json"
    path.write_text(json.dumps({"source-A": encoded, "source-B": encoded}), encoding="utf-8")
    with pytest.raises(ManifestVerificationError, match="duplicate"):
        load_trusted_public_keys(path)


def test_trust_store_v2_supports_key_rotation_with_distinct_keys(tmp_path):
    old_key = Ed25519PrivateKey.generate()
    new_key = Ed25519PrivateKey.generate()
    data = _trust_store({"key-old": old_key, "key-new": new_key})
    path = tmp_path / "rotation.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    store = load_trusted_public_keys(path)
    assert store.keys["key-old"]["issuer_entity_id"] == store.keys["key-new"]["issuer_entity_id"]
    assert store.keys["key-old"]["public_key"] != store.keys["key-new"]["public_key"]
