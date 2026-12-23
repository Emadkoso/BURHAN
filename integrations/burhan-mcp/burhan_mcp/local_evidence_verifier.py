"""Strict local Ed25519 verification for legacy and independent-issuer manifests.

Trust is configured by the host. A signature authenticates a key and signed
content; it does not establish the truth of a claim.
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
_REQUIRED_V1 = {
    "schema_version", "manifest_id", "claim_id", "source_id", "polarity",
    "scope", "evidence_sha256", "issued_at", "issuer_key_id",
}
_V2_FIELDS = _REQUIRED_V1 | {"assumption_roots"}
_V3_FIELDS = _V2_FIELDS | {"issuer_entity_id"}
_ALLOWED_FIELDS = _V3_FIELDS | {"signature"}


class ManifestVerificationError(ValueError):
    """Raised when a manifest or host trust store is malformed."""


@dataclass(frozen=True)
class TrustedIssuerStore:
    """Validated Trust Store v2; keys are bound to independent issuer entities."""
    issuers: Mapping[str, str]
    keys: Mapping[str, Mapping[str, Any]]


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
    issuer_entity_id: str | None = None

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
            "issuer_entity_id": self.issuer_entity_id,
            "reason": self.reason,
            "schema_version": self.schema_version,
            "assumption_roots": list(self.assumption_roots) if self.assumption_roots is not None else None,
        }


def _valid_identifier(value: Any) -> bool:
    return (
        isinstance(value, str) and bool(value) and value == value.strip()
        and value != "*" and not any(char in value for char in "*?")
    )


def _validate_manifest_shape(manifest: Mapping[str, Any], *, require_signature: bool) -> None:
    if not isinstance(manifest, Mapping):
        raise ManifestVerificationError("manifest must be a JSON object")
    keys = set(manifest)
    version = manifest.get("schema_version")
    if type(version) is not int or version not in {1, 2, 3}:
        raise ManifestVerificationError("unsupported manifest schema_version")
    fields = _REQUIRED_V1 if version == 1 else _V2_FIELDS if version == 2 else _V3_FIELDS
    required = fields | ({"signature"} if require_signature else set())
    if required - keys:
        raise ManifestVerificationError("manifest is missing required fields")
    if keys - _ALLOWED_FIELDS:
        raise ManifestVerificationError("manifest contains unsupported fields")
    if version == 1 and "assumption_roots" in keys:
        raise ManifestVerificationError("schema_version 1 does not support assumption_roots")
    if version < 3 and "issuer_entity_id" in keys:
        raise ManifestVerificationError("issuer_entity_id requires schema_version 3")
    for name in ("manifest_id", "claim_id", "source_id", "issued_at", "issuer_key_id"):
        if not _valid_identifier(manifest.get(name)):
            raise ManifestVerificationError(f"{name} must be a valid non-empty identifier")
    if version == 3 and not _valid_identifier(manifest.get("issuer_entity_id")):
        raise ManifestVerificationError("issuer_entity_id must be a valid non-empty identifier")
    if require_signature and (
        not isinstance(manifest.get("signature"), str) or not manifest["signature"]
        or manifest["signature"] != manifest["signature"].strip()
    ):
        raise ManifestVerificationError("signature must be a non-empty base64 string")
    if version < 3 and manifest["issuer_key_id"] != manifest["source_id"]:
        raise ManifestVerificationError("issuer_key_id must equal source_id for legacy manifests")
    if not isinstance(manifest.get("polarity"), str) or manifest["polarity"] not in {"support", "refute"}:
        raise ManifestVerificationError("polarity must be 'support' or 'refute'")
    scope = manifest.get("scope")
    if (not isinstance(scope, list) or not scope
            or any(not _valid_identifier(item) for item in scope)
            or len(set(scope)) != len(scope)):
        raise ManifestVerificationError("scope must contain unique, valid identifiers")
    if version >= 2:
        roots = manifest.get("assumption_roots")
        if (not isinstance(roots, list) or not roots
                or any(not _valid_identifier(item) for item in roots)
                or len(set(roots)) != len(roots)):
            raise ManifestVerificationError("assumption_roots must contain unique, valid identifiers")
    digest = manifest.get("evidence_sha256")
    if not isinstance(digest, str) or not _HEX_256.fullmatch(digest):
        raise ManifestVerificationError("evidence_sha256 must be a lowercase SHA-256 digest")


def canonical_manifest_payload(manifest: Mapping[str, Any]) -> bytes:
    """Return canonical UTF-8 bytes covered by the detached signature."""
    _validate_manifest_shape(manifest, require_signature=False)
    fields = _REQUIRED_V1 if manifest["schema_version"] == 1 else (
        _V2_FIELDS if manifest["schema_version"] == 2 else _V3_FIELDS
    )
    payload = {key: manifest[key] for key in fields}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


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


def load_trusted_public_keys(path: Union[str, Path]) -> Union[dict[str, str], TrustedIssuerStore]:
    """Load either the strict legacy flat map or the strict Trust Store v2 format."""
    trust_path = Path(path).expanduser()
    if not trust_path.exists():
        return {}
    try:
        data = json.loads(trust_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestVerificationError("trust store is unreadable or invalid JSON") from exc
    if not isinstance(data, dict):
        raise ManifestVerificationError("trust store must be a JSON object")

    if "schema_version" not in data:
        if any(not _valid_identifier(k) or not isinstance(v, str) or not v for k, v in data.items()):
            raise ManifestVerificationError("legacy trust store must map valid IDs to base64 public keys")
        seen: set[bytes] = set()
        for value in data.values():
            raw = _public_key_bytes(value)
            if raw in seen:
                raise ManifestVerificationError("duplicate public key bytes are not allowed")
            seen.add(raw)
        return dict(data)

    if set(data) != {"schema_version", "issuers", "keys"} or type(data.get("schema_version")) is not int or data["schema_version"] != 2:
        raise ManifestVerificationError("unsupported or ambiguous trust store schema")
    issuers, keys = data["issuers"], data["keys"]
    if not isinstance(issuers, dict) or not isinstance(keys, dict):
        raise ManifestVerificationError("Trust Store v2 issuers and keys must be objects")
    clean_issuers: dict[str, str] = {}
    for issuer_id, entry in issuers.items():
        if not _valid_identifier(issuer_id) or not isinstance(entry, dict) or set(entry) != {"status"}:
            raise ManifestVerificationError("invalid issuer entry or issuer identifier")
        if not isinstance(entry["status"], str) or entry["status"] not in {"active", "revoked"}:
            raise ManifestVerificationError("issuer status must be active or revoked")
        clean_issuers[issuer_id] = entry["status"]
    clean_keys: dict[str, dict[str, Any]] = {}
    seen_public_keys: set[bytes] = set()
    for key_id, entry in keys.items():
        if (not _valid_identifier(key_id) or not isinstance(entry, dict)
                or set(entry) != {"public_key", "issuer_entity_id", "allowed_source_ids", "status"}):
            raise ManifestVerificationError("invalid key entry or key identifier")
        issuer_id = entry["issuer_entity_id"]
        if not _valid_identifier(issuer_id) or issuer_id not in clean_issuers:
            raise ManifestVerificationError("key references an unknown issuer entity")
        if not isinstance(entry["status"], str) or entry["status"] not in {"active", "revoked"}:
            raise ManifestVerificationError("key status must be active or revoked")
        sources = entry["allowed_source_ids"]
        if (not isinstance(sources, list) or not sources
                or any(not _valid_identifier(source) for source in sources)
                or len(set(sources)) != len(sources)):
            raise ManifestVerificationError("allowed_source_ids must be unique valid identifiers")
        raw = _public_key_bytes(entry["public_key"])
        if raw in seen_public_keys:
            raise ManifestVerificationError("public key bytes must be unique across all keys and issuers")
        seen_public_keys.add(raw)
        clean_keys[key_id] = {
            "public_key": raw, "issuer_entity_id": issuer_id,
            "allowed_source_ids": frozenset(sources), "status": entry["status"],
        }
    return TrustedIssuerStore(clean_issuers, clean_keys)


def verify_signed_manifest(
    manifest: Mapping[str, Any],
    evidence: Union[str, bytes],
    trusted_public_keys: Union[Mapping[str, Union[str, bytes]], TrustedIssuerStore],
) -> ManifestVerification:
    """Verify manifest signature, host trust binding, and exact evidence digest."""
    _validate_manifest_shape(manifest, require_signature=True)
    if isinstance(evidence, str):
        evidence_bytes = evidence.encode("utf-8")
    elif isinstance(evidence, bytes):
        evidence_bytes = evidence
    else:
        raise ManifestVerificationError("evidence must be text or bytes")
    version = manifest["schema_version"]
    key_id = manifest["issuer_key_id"]
    entity_id = manifest.get("issuer_entity_id")
    common = {
        "manifest_id": manifest["manifest_id"], "claim_id": manifest["claim_id"],
        "source_id": manifest["source_id"], "polarity": manifest["polarity"],
        "scope": tuple(manifest["scope"]), "evidence_sha256": manifest["evidence_sha256"],
        "issuer_key_id": key_id, "schema_version": version,
        "assumption_roots": tuple(manifest["assumption_roots"]) if version >= 2 else None,
        "issuer_entity_id": entity_id,
    }

    if isinstance(trusted_public_keys, TrustedIssuerStore):
        if version != 3:
            return ManifestVerification(False, False, False, **common, reason="manifest_v3_required_for_trust_store_v2")
        key = trusted_public_keys.keys.get(key_id)
        if key is None:
            return ManifestVerification(False, False, False, **common, reason="issuer_key_not_trusted")
        if trusted_public_keys.issuers.get(key["issuer_entity_id"]) != "active" or key["status"] != "active":
            return ManifestVerification(False, False, False, **common, reason="issuer_or_key_revoked")
        if entity_id != key["issuer_entity_id"]:
            return ManifestVerification(False, False, False, **common, reason="issuer_entity_mismatch")
        if manifest["source_id"] not in key["allowed_source_ids"]:
            return ManifestVerification(False, False, False, **common, reason="source_not_authorized")
        public_value = key["public_key"]
    else:
        if version == 3:
            return ManifestVerification(False, False, False, **common, reason="trust_store_v2_required_for_manifest_v3")
        if key_id not in trusted_public_keys:
            return ManifestVerification(False, False, False, **common, reason="issuer_key_not_trusted")
        public_value = trusted_public_keys[key_id]

    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        public_key = Ed25519PublicKey.from_public_bytes(_public_key_bytes(public_value))
        signature = base64.b64decode(manifest["signature"], validate=True)
        if len(signature) != 64:
            raise ManifestVerificationError("Ed25519 signatures must be exactly 64 bytes")
        public_key.verify(signature, canonical_manifest_payload(manifest))
    except ImportError as exc:
        raise RuntimeError("Ed25519 verification requires the 'cryptography' package") from exc
    except InvalidSignature:
        return ManifestVerification(False, False, False, **common, reason="invalid_signature")
    except (binascii.Error, ValueError) as exc:
        raise ManifestVerificationError("signature or public key encoding is invalid") from exc

    if sha256(evidence_bytes).hexdigest() != manifest["evidence_sha256"]:
        return ManifestVerification(False, True, False, **common, reason="evidence_digest_mismatch")
    return ManifestVerification(True, True, True, **common, reason="verified")
