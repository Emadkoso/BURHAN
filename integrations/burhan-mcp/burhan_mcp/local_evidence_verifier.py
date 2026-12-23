"""Local Ed25519 verification for BURHAN evidence manifests.

A valid result authenticates the configured issuer and verifies that the exact
submitted evidence bytes match the digest signed in the manifest. It is not a
truth oracle. In this v1 local trust-store format, issuer_key_id must equal
source_id so a trusted key cannot authenticate an arbitrary claimed source.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any, Mapping, Union

_HEX_256 = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED_FIELDS = {
    "schema_version", "manifest_id", "claim_id", "source_id", "polarity",
    "scope", "evidence_sha256", "issued_at", "issuer_key_id",
}
_V2_FIELDS = _REQUIRED_FIELDS | {"assumption_roots"}
_ALLOWED_FIELDS = _V2_FIELDS | {"signature"}


class ManifestVerificationError(ValueError):
    """Raised when a manifest is malformed or cannot be safely evaluated."""


@dataclass(frozen=True)
class ManifestVerification:
    valid: bool
    source_authenticated: bool
    content_verified: bool
    manifest_id: str
    claim_id: str
    source_id: str
    polarity: str
    scope: tuple[str, ...]
    evidence_sha256: str
    issuer_key_id: str
    reason: str
    schema_version: int = 1
    assumption_roots: tuple[str, ...] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "source_authenticated": self.source_authenticated,
            "content_verified": self.content_verified,
            "manifest_id": self.manifest_id,
            "claim_id": self.claim_id,
            "source_id": self.source_id,
            "polarity": self.polarity,
            "scope": list(self.scope),
            "evidence_sha256": self.evidence_sha256,
            "issuer_key_id": self.issuer_key_id,
            "reason": self.reason,
            "schema_version": self.schema_version,
            "assumption_roots": list(self.assumption_roots) if self.assumption_roots is not None else None,
        }


def _validate_manifest_shape(manifest: Mapping[str, Any], *, require_signature: bool) -> None:
    if not isinstance(manifest, Mapping):
        raise ManifestVerificationError("manifest must be a JSON object")
    keys = set(manifest)
    version = manifest.get("schema_version")
    if type(version) is not int or version not in {1, 2}:
        raise ManifestVerificationError("unsupported manifest schema_version")
    version_fields = _REQUIRED_FIELDS if version == 1 else _V2_FIELDS
    required = version_fields | ({"signature"} if require_signature else set())
    missing = required - keys
    unknown = keys - _ALLOWED_FIELDS
    if missing:
        raise ManifestVerificationError("manifest is missing required fields")
    if unknown:
        raise ManifestVerificationError("manifest contains unsupported fields")
    if version == 1 and "assumption_roots" in keys:
        raise ManifestVerificationError("schema_version 1 does not support assumption_roots")
    for name in ("manifest_id", "claim_id", "source_id", "issued_at", "issuer_key_id"):
        if not isinstance(manifest.get(name), str) or not manifest[name].strip():
            raise ManifestVerificationError(f"{name} must be a non-empty string")
    if require_signature and (
        not isinstance(manifest.get("signature"), str) or not manifest["signature"].strip()
    ):
        raise ManifestVerificationError("signature must be a non-empty string")
    if manifest["issuer_key_id"] != manifest["source_id"]:
        raise ManifestVerificationError(
            "issuer_key_id must equal source_id in local trust-store v1"
        )
    polarity = manifest.get("polarity")
    if not isinstance(polarity, str) or polarity not in {"support", "refute"}:
        raise ManifestVerificationError("polarity must be 'support' or 'refute'")
    scope = manifest.get("scope")
    if (
        not isinstance(scope, list) or not scope
        or any(not isinstance(item, str) or not item.strip() for item in scope)
        or len(set(scope)) != len(scope)
    ):
        raise ManifestVerificationError("scope must contain unique, non-empty strings")
    if version == 2:
        roots = manifest.get("assumption_roots")
        if (not isinstance(roots, list) or not roots
                or any(not isinstance(item, str) or not item.strip() for item in roots)
                or len(set(roots)) != len(roots)):
            raise ManifestVerificationError("assumption_roots must contain unique, non-empty strings")
    digest = manifest.get("evidence_sha256")
    if not isinstance(digest, str) or not _HEX_256.fullmatch(digest):
        raise ManifestVerificationError("evidence_sha256 must be a lowercase SHA-256 hex digest")


def canonical_manifest_payload(manifest: Mapping[str, Any]) -> bytes:
    """Return canonical UTF-8 bytes to be signed; signature may be omitted."""
    _validate_manifest_shape(manifest, require_signature=False)
    fields = _REQUIRED_FIELDS if manifest["schema_version"] == 1 else _V2_FIELDS
    payload = {key: manifest[key] for key in fields}
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")


def load_trusted_public_keys(path: Union[str, Path]) -> dict[str, str]:
    """Load a host-owned JSON map of source/key IDs to base64 Ed25519 public keys.

    Missing trust-store files produce an empty trust set. Malformed files fail
    closed instead of silently disabling or weakening trust policy.
    """
    trust_path = Path(path).expanduser()
    if not trust_path.exists():
        return {}
    try:
        data = json.loads(trust_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestVerificationError("trusted public-key store is unreadable or invalid JSON") from exc
    if not isinstance(data, dict) or any(
        not isinstance(key, str) or not key.strip()
        or not isinstance(value, str) or not value.strip()
        for key, value in data.items()
    ):
        raise ManifestVerificationError("trusted public-key store must map source IDs to base64 strings")
    for value in data.values():
        _public_key_bytes(value)
    return dict(data)


def _public_key_bytes(value: Union[str, bytes]) -> bytes:
    if isinstance(value, bytes):
        raw = value
    elif isinstance(value, str):
        try:
            raw = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ManifestVerificationError("trusted public key is not valid base64") from exc
    else:
        raise ManifestVerificationError("trusted public keys must be bytes or base64 strings")
    if len(raw) != 32:
        raise ManifestVerificationError("Ed25519 public keys must be exactly 32 bytes")
    return raw


def verify_signed_manifest(
    manifest: Mapping[str, Any],
    evidence: Union[str, bytes],
    trusted_public_keys: Mapping[str, Union[str, bytes]],
) -> ManifestVerification:
    """Verify signature and evidence bytes against host-configured source keys."""
    _validate_manifest_shape(manifest, require_signature=True)
    if isinstance(evidence, str):
        evidence_bytes = evidence.encode("utf-8")
    elif isinstance(evidence, bytes):
        evidence_bytes = evidence
    else:
        raise ManifestVerificationError("evidence must be text or bytes")
    if not isinstance(trusted_public_keys, Mapping):
        raise ManifestVerificationError("trusted_public_keys must be host configuration")

    key_id = manifest["issuer_key_id"]
    common = {
        "manifest_id": manifest["manifest_id"],
        "claim_id": manifest["claim_id"],
        "source_id": manifest["source_id"],
        "polarity": manifest["polarity"],
        "scope": tuple(manifest["scope"]),
        "evidence_sha256": manifest["evidence_sha256"],
        "issuer_key_id": key_id,
        "schema_version": manifest["schema_version"],
        "assumption_roots": tuple(manifest["assumption_roots"]) if manifest["schema_version"] == 2 else None,
    }
    if key_id not in trusted_public_keys:
        return ManifestVerification(
            False, False, False, **common, reason="issuer_key_not_trusted",
        )

    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        public_key = Ed25519PublicKey.from_public_bytes(
            _public_key_bytes(trusted_public_keys[key_id])
        )
        signature = base64.b64decode(manifest["signature"], validate=True)
        if len(signature) != 64:
            raise ManifestVerificationError("Ed25519 signatures must be exactly 64 bytes")
        public_key.verify(signature, canonical_manifest_payload(manifest))
    except ImportError as exc:
        raise RuntimeError(
            "Ed25519 verification requires the 'cryptography' package"
        ) from exc
    except InvalidSignature:
        return ManifestVerification(
            False, False, False, **common, reason="invalid_signature",
        )
    except (binascii.Error, ValueError) as exc:
        raise ManifestVerificationError("signature or public key encoding is invalid") from exc

    actual_digest = sha256(evidence_bytes).hexdigest()
    if actual_digest != manifest["evidence_sha256"]:
        return ManifestVerification(
            False, True, False, **common, reason="evidence_digest_mismatch",
        )
    return ManifestVerification(
        True, True, True, **common, reason="verified",
    )
