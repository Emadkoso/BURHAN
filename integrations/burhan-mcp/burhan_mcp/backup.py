"""Authenticated, recipient-encrypted BURHAN recovery bundles.

The bundle contains only the TII memory snapshot, KAE ledger, and public
trusted-issuer keys. It is encrypted before leaving the BURHAN process.
"""
from __future__ import annotations

import base64
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import tempfile
import json
from typing import Mapping
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_MAGIC = b"BRHREC01"
_VERSION_INFO = b"BURHAN-RECOVERY-v1"
_ALLOWED = {"memory.json", "kae-ledger.json", "trusted-keys.json"}
_HEADER_SIZE = len(_MAGIC) + 32 + 16 + 12


def _decode_key(value: str, expected_length: int, label: str) -> bytes:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be configured as base64")
    try:
        raw = base64.b64decode(value.strip(), validate=True)
    except Exception as exc:
        raise ValueError(f"{label} is not valid base64") from exc
    if len(raw) != expected_length:
        raise ValueError(f"{label} must decode to {expected_length} bytes")
    return raw


def _derive_key(shared_secret: bytes, salt: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=_VERSION_INFO,
    ).derive(shared_secret)


def create_encrypted_backup(
    files: Mapping[str, bytes], recipient_public_key_b64: str
) -> bytes:
    """Create a versioned X25519 + HKDF-SHA256 + AES-256-GCM bundle."""
    if set(files) != _ALLOWED:
        raise ValueError("backup must contain exactly the three BURHAN recovery files")
    normalized: dict[str, bytes] = {}
    for name in sorted(_ALLOWED):
        value = files[name]
        if not isinstance(value, bytes) or not value:
            raise ValueError(f"{name} must contain non-empty bytes")
        normalized[name] = value

    # Refuse malformed JSON snapshots before encrypting them.
    for name in ("memory.json", "kae-ledger.json", "trusted-keys.json"):
        try:
            decoded = json.loads(normalized[name].decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"{name} is not valid UTF-8 JSON") from exc
        expected_type = list if name == "kae-ledger.json" else dict
        if not isinstance(decoded, expected_type):
            raise ValueError(f"{name} has an unexpected JSON root type")

    manifest = {
        "schema_version": 1,
        "scope": "burhan-single-tenant-recovery",
        "files": {name: sha256(data).hexdigest() for name, data in normalized.items()},
    }
    archive_buffer = BytesIO()
    with ZipFile(archive_buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in normalized.items():
            archive.writestr(name, data)
        archive.writestr(
            "backup-manifest.json",
            json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        )
    plaintext = archive_buffer.getvalue()

    recipient_raw = _decode_key(recipient_public_key_b64, 32, "BURHAN_BACKUP_PUBLIC_KEY")
    recipient = X25519PublicKey.from_public_bytes(recipient_raw)
    ephemeral = X25519PrivateKey.generate()
    ephemeral_public = ephemeral.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    salt = os.urandom(16)
    nonce = os.urandom(12)
    shared_secret = ephemeral.exchange(recipient)
    key = _derive_key(shared_secret, salt)
    associated_data = _MAGIC + ephemeral_public + salt + nonce
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    return associated_data + ciphertext


def decrypt_and_verify_backup(
    bundle: bytes, recipient_private_key_b64: str
) -> dict[str, bytes]:
    """Decrypt a recovery bundle and verify its exact file set and SHA-256 manifest."""
    if not isinstance(bundle, bytes) or len(bundle) <= _HEADER_SIZE + 16:
        raise ValueError("recovery bundle is truncated")
    if bundle[:len(_MAGIC)] != _MAGIC:
        raise ValueError("unsupported recovery bundle format")
    offset = len(_MAGIC)
    ephemeral_public = bundle[offset:offset + 32]
    offset += 32
    salt = bundle[offset:offset + 16]
    offset += 16
    nonce = bundle[offset:offset + 12]
    offset += 12
    associated_data = bundle[:_HEADER_SIZE]

    private_raw = _decode_key(
        recipient_private_key_b64, 32, "BURHAN_BACKUP_PRIVATE_KEY"
    )
    private_key = X25519PrivateKey.from_private_bytes(private_raw)
    try:
        shared_secret = private_key.exchange(
            X25519PublicKey.from_public_bytes(ephemeral_public)
        )
        plaintext = AESGCM(_derive_key(shared_secret, salt)).decrypt(
            nonce, bundle[offset:], associated_data
        )
    except Exception as exc:
        raise ValueError("recovery bundle authentication failed") from exc

    try:
        with ZipFile(BytesIO(plaintext), "r") as archive:
            names = archive.namelist()
            expected = _ALLOWED | {"backup-manifest.json"}
            if len(names) != len(expected) or set(names) != expected:
                raise ValueError("recovery archive has an unexpected file set")
            files = {name: archive.read(name) for name in _ALLOWED}
            manifest = json.loads(archive.read("backup-manifest.json").decode("utf-8"))
    except (OSError, KeyError, BadZipFile, json.JSONDecodeError) as exc:
        raise ValueError("recovery archive is invalid") from exc

    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != 1
        or manifest.get("scope") != "burhan-single-tenant-recovery"
        or not isinstance(manifest.get("files"), dict)
        or set(manifest["files"]) != _ALLOWED
    ):
        raise ValueError("recovery manifest is invalid")
    for name, data in files.items():
        if sha256(data).hexdigest() != manifest["files"][name]:
            raise ValueError(f"recovery integrity check failed for {name}")
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"{name} is not valid UTF-8 JSON") from exc
        expected_type = list if name == "kae-ledger.json" else dict
        if not isinstance(parsed, expected_type):
            raise ValueError(f"{name} has an unexpected JSON root type")
    return files


def restore_backup_to_directory(
    bundle: bytes, recipient_private_key_b64: str, destination: str | Path
) -> Path:
    """Restore verified files into a new/empty directory without overwriting data."""
    files = decrypt_and_verify_backup(bundle, recipient_private_key_b64)
    target = Path(destination).expanduser()
    if target.is_symlink():
        raise ValueError("restore destination must not be a symbolic link")
    target = Path(os.path.abspath(str(target)))
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise FileExistsError("restore destination must be a new or empty directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".burhan-restore-", dir=str(target.parent)))
    try:
        for name, data in files.items():
            output = staging / name
            with output.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                output.chmod(0o600)
            except OSError:
                pass
        if target.exists():
            target.rmdir()
        os.replace(staging, target)
        return target
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def public_key_b64(private_key: X25519PrivateKey) -> str:
    """Return the base64 raw public key for provisioning on the BURHAN host."""
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")
