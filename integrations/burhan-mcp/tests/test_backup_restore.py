"""Offline backup/restore rehearsal for the BURHAN MCP persistence boundary.

This is a filesystem-level test harness, not a cloud backup implementation.
It uses synthetic tenant data and never accesses production services.
"""
from __future__ import annotations

import base64
from hashlib import sha256
import json
from pathlib import Path
import shutil

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from burhan import PortableMemorySDK
from burhan_mcp.local_evidence_verifier import (
    canonical_manifest_payload,
    load_trusted_public_keys,
)
from burhan_mcp.service import MemoryService


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def _signed_manifest(private_key: Ed25519PrivateKey, evidence: str) -> dict:
    manifest = {
        "schema_version": 1,
        "manifest_id": "restore-evidence-001",
        "claim_id": "restore-claim-001",
        "source_id": "restore-issuer-001",
        "polarity": "support",
        "scope": ["project:BURHAN", "environment:synthetic"],
        "evidence_sha256": sha256(evidence.encode("utf-8")).hexdigest(),
        "issued_at": "2026-12-24T00:00:00Z",
        "issuer_key_id": "restore-issuer-001",
    }
    manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload(manifest))
    ).decode("ascii")
    return manifest


def _make_service(root: Path, *, allow_writes: bool) -> MemoryService:
    root.mkdir(parents=True, exist_ok=True)
    trust_path = root / "trusted-keys.json"
    sdk = PortableMemorySDK(
        lambda messages: '{"response":"offline","tool_call":null}',
        agent_id="synthetic-restore-tenant",
        storage_path=str(root / "memory.json"),
    )
    return MemoryService(
        sdk,
        allow_writes=allow_writes,
        kae_storage_path=str(root / "kae-ledger.json"),
        trusted_public_keys=load_trusted_public_keys(trust_path),
    )


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_backup_manifest(backup_dir: Path, filenames: tuple[str, ...]) -> dict:
    files = {name: _sha256(backup_dir / name) for name in filenames}
    manifest = {
        "schema_version": 1,
        "scope": "synthetic-single-tenant-mcp",
        "files": files,
    }
    (backup_dir / "backup-manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def _verify_backup(backup_dir: Path, manifest: dict) -> bool:
    if manifest.get("schema_version") != 1:
        return False
    if manifest.get("scope") != "synthetic-single-tenant-mcp":
        return False
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) != {
        "memory.json", "kae-ledger.json", "trusted-keys.json"
    }:
        return False
    for name, expected_digest in files.items():
        path = backup_dir / name
        if not path.is_file() or not isinstance(expected_digest, str):
            return False
        if _sha256(path) != expected_digest:
            return False
    return True


def test_synthetic_backup_restore_preserves_memory_kae_and_trust(tmp_path):
    source = tmp_path / "source"
    backup = tmp_path / "backup"
    restored = tmp_path / "restored"
    private_key = Ed25519PrivateKey.generate()
    evidence = "Synthetic signed evidence survives a verified backup restore."

    source.mkdir()
    (source / "trusted-keys.json").write_text(
        json.dumps({"restore-issuer-001": _public_key_b64(private_key)}),
        encoding="utf-8",
    )
    original = _make_service(source, allow_writes=True)
    original.remember("project", "status", "restore-ready")
    original.kae_add_signed_evidence(
        _signed_manifest(private_key, evidence), evidence
    )

    filenames = ("memory.json", "kae-ledger.json", "trusted-keys.json")
    assert all((source / name).is_file() for name in filenames)
    backup.mkdir()
    for name in filenames:
        shutil.copy2(source / name, backup / name)
    manifest = _write_backup_manifest(backup, filenames)
    assert _verify_backup(backup, manifest) is True

    restored.mkdir()
    for name in filenames:
        shutil.copy2(backup / name, restored / name)
    # Verify the restored snapshot against the immutable backup before any
    # post-restore writes legitimately advance the recovered ledger.
    assert all(
        _sha256(backup / name) == _sha256(restored / name)
        for name in filenames
    )
    assert _verify_backup(backup, manifest) is True
    recovered = _make_service(restored, allow_writes=True)

    memory = recovered.recall(entity="project", slot="status")
    assert memory["memory_hits"] == 1
    assert any(item.get("value") == "restore-ready" for item in memory["facts"])
    assessment = recovered.kae_assess_claim(
        "restore-claim-001", ["project:BURHAN", "environment:synthetic"]
    )
    assert assessment["state"] == "SUPPORTED"
    assert assessment["ledger_valid"] is True
    assert assessment["evidence"][0]["evidence_id"] == "restore-evidence-001"

    # Prove the restored trust store can authenticate a fresh admission,
    # rather than only proving that its bytes match the source copy.
    followup_evidence = "A second synthetic statement authenticated after restore."
    followup_manifest = _signed_manifest(private_key, followup_evidence)
    followup_manifest["manifest_id"] = "restore-evidence-002"
    followup_manifest["claim_id"] = "restore-claim-002"
    followup_manifest["evidence_sha256"] = sha256(
        followup_evidence.encode("utf-8")
    ).hexdigest()
    followup_manifest["signature"] = base64.b64encode(
        private_key.sign(canonical_manifest_payload({
            key: value for key, value in followup_manifest.items()
            if key != "signature"
        }))
    ).decode("ascii")
    admitted_after_restore = recovered.kae_add_signed_evidence(
        followup_manifest, followup_evidence
    )
    assert admitted_after_restore["recorded"] is True
    assert admitted_after_restore["source_authenticated"] is True
    assert admitted_after_restore["content_verified"] is True

    # New admissions may change the recovered ledger; the backup itself
    # must remain byte-for-byte intact and continue to verify.
    assert _verify_backup(backup, manifest) is True


def test_backup_verification_fails_closed_on_tampered_or_missing_file(tmp_path):
    backup = tmp_path / "backup"
    backup.mkdir()
    filenames = ("memory.json", "kae-ledger.json", "trusted-keys.json")
    for name in filenames:
        (backup / name).write_text("synthetic", encoding="utf-8")
    manifest = _write_backup_manifest(backup, filenames)
    assert _verify_backup(backup, manifest) is True

    (backup / "kae-ledger.json").write_text("tampered", encoding="utf-8")
    assert _verify_backup(backup, manifest) is False

    (backup / "kae-ledger.json").unlink()
    assert _verify_backup(backup, manifest) is False
