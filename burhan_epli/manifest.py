"""Canonical manifest serialization and checksum helpers."""
import hashlib
import json
from datetime import datetime, timezone

SCHEMA = "burhan.epli.envelope.v1"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def manifest_checksum(manifest):
    payload = dict(manifest)
    integrity = dict(payload.get("integrity", {}))
    integrity.pop("manifest_sha256", None)
    payload["integrity"] = integrity
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def seal_manifest(manifest):
    manifest.setdefault("integrity", {})
    manifest["integrity"]["manifest_sha256"] = manifest_checksum(manifest)
    return manifest


def validate_manifest(manifest):
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        raise ValueError("unsupported or malformed manifest schema")
    required = ("envelope_id", "content", "source", "ingestion", "retention", "derivatives", "storage", "integrity")
    if any(key not in manifest for key in required):
        raise ValueError("manifest is missing required sections")
    content = manifest["content"]
    digest = content.get("sha256", "")
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("invalid content SHA-256")
    if not isinstance(content.get("size_bytes"), int) or content["size_bytes"] < 0:
        raise ValueError("invalid content size")
    if not manifest.get("envelope_id"):
        raise ValueError("missing envelope_id")
    return True
