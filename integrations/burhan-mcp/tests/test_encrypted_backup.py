from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from burhan_mcp.backup import (
    create_encrypted_backup,
    decrypt_and_verify_backup,
    public_key_b64,
)


def _private_key_b64(key: X25519PrivateKey) -> str:
    raw = key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return base64.b64encode(raw).decode("ascii")


def _sample_files() -> dict[str, bytes]:
    return {
        "memory.json": b'{"facts":[{"entity":"project","slot":"state","value":"ok"}]}',
        "kae-ledger.json": b'{"events":[],"schema_version":1}',
        "trusted-keys.json": b'{"issuer-1":"cHVibGljLWtleQ=="}',
    }


def test_encrypted_backup_round_trip_and_no_plaintext_leak():
    private = X25519PrivateKey.generate()
    bundle = create_encrypted_backup(_sample_files(), public_key_b64(private))
    assert bundle.startswith(b"BRHREC01")
    assert b'"facts"' not in bundle
    assert b'"issuer-1"' not in bundle
    restored = decrypt_and_verify_backup(bundle, _private_key_b64(private))
    assert restored == _sample_files()


def test_wrong_private_key_fails_closed():
    recipient = X25519PrivateKey.generate()
    other = X25519PrivateKey.generate()
    bundle = create_encrypted_backup(_sample_files(), public_key_b64(recipient))
    with pytest.raises(ValueError, match="authentication failed"):
        decrypt_and_verify_backup(bundle, _private_key_b64(other))


def test_tampered_ciphertext_fails_authentication():
    private = X25519PrivateKey.generate()
    bundle = bytearray(create_encrypted_backup(_sample_files(), public_key_b64(private)))
    bundle[-1] ^= 1
    with pytest.raises(ValueError, match="authentication failed"):
        decrypt_and_verify_backup(bytes(bundle), _private_key_b64(private))


def test_missing_or_extra_files_are_rejected():
    private = X25519PrivateKey.generate()
    with pytest.raises(ValueError, match="exactly"):
        create_encrypted_backup(
            {"memory.json": b"{}", "kae-ledger.json": b"{}"},
            public_key_b64(private),
        )


def test_invalid_snapshot_json_is_rejected():
    private = X25519PrivateKey.generate()
    files = _sample_files()
    files["memory.json"] = b"not-json"
    with pytest.raises(ValueError, match="valid UTF-8 JSON"):
        create_encrypted_backup(files, public_key_b64(private))
