"""Decision-receipt HMAC; separate from evidence-registry attestation."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from typing import Any, Mapping


class AttestationConfigurationError(RuntimeError):
    pass


def canonical_json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load_receipt_secret(*, allow_ephemeral: bool = False) -> tuple[bytes, bool]:
    raw = os.environ.get("BURHAN_ATTESTATION_SECRET")
    local_mode = os.environ.get("BURHAN_ENV", "").lower() in {"local", "test", "demo"}
    ephemeral_allowed = (
        allow_ephemeral
        and local_mode
        and os.environ.get("BURHAN_ALLOW_EPHEMERAL_SECRET") == "1"
    )
    if raw is None:
        if ephemeral_allowed:
            return secrets.token_bytes(32), True
        raise AttestationConfigurationError("BURHAN_ATTESTATION_SECRET is required")
    key = raw.encode("utf-8")
    if len(key) < 32:
        if ephemeral_allowed:
            return secrets.token_bytes(32), True
        raise AttestationConfigurationError("BURHAN_ATTESTATION_SECRET must be at least 32 UTF-8 bytes")
    return key, False


def sign_receipt(fields: Mapping[str, Any], secret: bytes) -> str:
    return hmac.new(secret, canonical_json(fields), hashlib.sha256).hexdigest()


def verify_receipt(fields: Mapping[str, Any], signature: str, secret: bytes) -> bool:
    if not isinstance(signature, str) or len(signature) != 64:
        return False
    expected = sign_receipt(fields, secret)
    return hmac.compare_digest(signature, expected)


# This HMAC authenticates a receipt for parties sharing the secret. It is not
# asymmetric third-party PKI and does not provide Ed25519-style public verification.
