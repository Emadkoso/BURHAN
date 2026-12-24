from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from burhan_mcp.server import build_service
from burhan_mcp.backup import (
    create_encrypted_backup,
    decrypt_and_verify_backup,
    public_key_b64,
    restore_backup_to_directory,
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


def test_restore_writes_verified_files_to_new_directory(tmp_path):
    private = X25519PrivateKey.generate()
    bundle = create_encrypted_backup(_sample_files(), public_key_b64(private))
    destination = tmp_path / "recovered"
    restored = restore_backup_to_directory(
        bundle, _private_key_b64(private), destination
    )
    assert restored == destination
    assert {path.name: path.read_bytes() for path in destination.iterdir()} == _sample_files()


def test_restore_refuses_to_overwrite_nonempty_destination(tmp_path):
    private = X25519PrivateKey.generate()
    bundle = create_encrypted_backup(_sample_files(), public_key_b64(private))
    destination = tmp_path / "existing"
    destination.mkdir()
    marker = destination / "keep.txt"
    marker.write_text("do not overwrite", encoding="utf-8")
    with pytest.raises(FileExistsError, match="new or empty"):
        restore_backup_to_directory(bundle, _private_key_b64(private), destination)
    assert marker.read_text(encoding="utf-8") == "do not overwrite"


def test_service_snapshot_contains_all_three_consistent_files(tmp_path, monkeypatch):
    memory_path = tmp_path / "memory.json"
    kae_path = tmp_path / "kae.json"
    trust_path = tmp_path / "trusted-keys.json"
    monkeypatch.setenv("BURHAN_AGENT_ID", "backup-test-agent")
    monkeypatch.setenv("BURHAN_STORAGE_PATH", str(memory_path))
    monkeypatch.setenv("BURHAN_KAE_LEDGER_PATH", str(kae_path))
    monkeypatch.setenv("BURHAN_KAE_TRUSTED_KEYS_PATH", str(trust_path))
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "true")
    service = build_service()
    service.remember("project", "status", "backup-ready")
    snapshot = service.backup_snapshot_files()
    assert set(snapshot) == {"memory.json", "kae-ledger.json", "trusted-keys.json"}
    assert b"backup-ready" in snapshot["memory.json"]
    assert snapshot["trusted-keys.json"] == b"{}"
    assert isinstance(__import__("json").loads(snapshot["kae-ledger.json"]), dict)
