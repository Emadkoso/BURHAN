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
