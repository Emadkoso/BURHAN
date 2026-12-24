"""Research-only reference gate for purpose-bound disclosure.

This module is isolated under research/. It is not imported by BURHAN runtime.
"""
from __future__ import annotations
from typing import Any, Mapping

ALLOWED = "ALLOW"
ERROR_AUTHORIZATION_MISSING = "DISCLOSURE_AUTHORIZATION_MISSING"
ERROR_AUTHORIZATION_INVALID = "DISCLOSURE_AUTHORIZATION_INVALID"
ERROR_AUTHORIZATION_EXPIRED = "DISCLOSURE_AUTHORIZATION_EXPIRED"
ERROR_AUTHORIZATION_REVOKED = "DISCLOSURE_AUTHORIZATION_REVOKED"
ERROR_PURPOSE_MISMATCH = "DISCLOSURE_PURPOSE_MISMATCH"
ERROR_RECIPIENT_MISMATCH = "DISCLOSURE_RECIPIENT_MISMATCH"
ERROR_FIELD_NOT_AUTHORIZED = "DISCLOSURE_FIELD_NOT_AUTHORIZED"


def check_disclosure(request: Mapping[str, Any],
                     grant: Mapping[str, Any] | None, *, now: int) -> str:
    """Return ALLOW or one deterministic fail-closed error code.

    Request keys: purpose, recipient, requested_fields.
    Grant keys: purpose, recipient, authorized_fields, expires_at, revoked.
    This function does not authenticate the grant issuer or establish lawful
    consent; it checks only the supplied contract fields.
    """
    if grant is None:
        return ERROR_AUTHORIZATION_MISSING
    if not isinstance(request, Mapping) or not isinstance(grant, Mapping):
        return ERROR_AUTHORIZATION_INVALID
    if isinstance(now, bool) or not isinstance(now, int):
        return ERROR_AUTHORIZATION_INVALID

    purpose = request.get("purpose")
    recipient = request.get("recipient")
    requested = request.get("requested_fields")
    grant_purpose = grant.get("purpose")
    grant_recipient = grant.get("recipient")
    authorized = grant.get("authorized_fields")
    expires_at = grant.get("expires_at")
    revoked = grant.get("revoked")

    if not all(isinstance(x, str) and x.strip() for x in
               (purpose, recipient, grant_purpose, grant_recipient)):
        return ERROR_AUTHORIZATION_INVALID
    if not isinstance(requested, (list, tuple, set, frozenset)) or not requested:
        return ERROR_AUTHORIZATION_INVALID
    if any(not isinstance(x, str) or not x.strip() for x in requested):
        return ERROR_AUTHORIZATION_INVALID
    if len(set(requested)) != len(requested):
        return ERROR_AUTHORIZATION_INVALID
    if not isinstance(authorized, (list, tuple, set, frozenset)):
        return ERROR_AUTHORIZATION_INVALID
    if any(not isinstance(x, str) or not x.strip() for x in authorized):
        return ERROR_AUTHORIZATION_INVALID
    if isinstance(expires_at, bool) or not isinstance(expires_at, int):
        return ERROR_AUTHORIZATION_INVALID
    if not isinstance(revoked, bool):
        return ERROR_AUTHORIZATION_INVALID

    if revoked:
        return ERROR_AUTHORIZATION_REVOKED
    if now >= expires_at:
        return ERROR_AUTHORIZATION_EXPIRED
    if purpose != grant_purpose:
        return ERROR_PURPOSE_MISMATCH
    if recipient != grant_recipient:
        return ERROR_RECIPIENT_MISMATCH
    if not set(requested).issubset(set(authorized)):
        return ERROR_FIELD_NOT_AUTHORIZED
    return ALLOWED
