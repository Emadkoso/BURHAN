"""Runtime invariant enforcement backed only by host-owned policy.

Request/model/MCP payloads are never consulted for grants or consequence caps.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Union


class PolicyProviderError(PermissionError):
    """A policy could not be obtained or did not satisfy its contract."""


class PolicyProvider:
    """Host-owned policy source interface."""

    def get_disclosure_grant(self, purpose: str, recipient: str) -> Optional[Mapping[str, Any]]:
        raise NotImplementedError

    def get_consequence_cap(self, consequence_type: str) -> Optional[Mapping[str, Any]]:
        raise NotImplementedError


class FilePolicyProvider(PolicyProvider):
    """Optional local JSON policy provider.

    The file is read on every lookup so revocations and expiry changes take
    effect without restarting the host. Protect the file with host OS access
    controls; it must never be writable by an MCP client or model.
    """

    def __init__(self, path: Union[str, Path]) -> None:
        self.path = Path(path).expanduser()

    def _load(self) -> Mapping[str, Any]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise PolicyProviderError("policy file unavailable or malformed") from exc
        if (not isinstance(raw, dict) or type(raw.get("schema_version")) is not int
                or raw.get("schema_version") != 1):
            raise PolicyProviderError("unsupported or malformed policy document")
        grants = raw.get("disclosure_grants", [])
        caps = raw.get("consequence_caps", [])
        if (not isinstance(grants, list) or not isinstance(caps, list)
                or any(not isinstance(item, dict) for item in grants)
                or any(not isinstance(item, dict) for item in caps)):
            raise PolicyProviderError("policy collections contain malformed entries")
        for grant in grants:
            fields = grant.get("authorized_fields")
            if (
                not isinstance(grant.get("purpose"), str) or not grant["purpose"].strip()
                or not isinstance(grant.get("recipient"), str) or not grant["recipient"].strip()
                or not isinstance(fields, list) or not fields
                or any(not isinstance(field, str) or not field.strip() for field in fields)
                or len(set(fields)) != len(fields)
                or type(grant.get("revoked")) is not bool
            ):
                raise PolicyProviderError("malformed disclosure grant in policy document")
            _expiry(grant.get("expires_at"))
        for cap in caps:
            maximum = cap.get("max_amount")
            if (
                not isinstance(cap.get("consequence_type"), str)
                or not cap["consequence_type"].strip()
                or isinstance(maximum, bool)
                or not isinstance(maximum, (int, float, Decimal))
                or not Decimal(str(maximum)).is_finite()
                or Decimal(str(maximum)) < 0
            ):
                raise PolicyProviderError("malformed consequence cap in policy document")
        return raw

    def get_disclosure_grant(self, purpose: str, recipient: str) -> Optional[Mapping[str, Any]]:
        raw = self._load()
        matches = [
            item for item in raw["disclosure_grants"]
            if isinstance(item, dict)
            and item.get("purpose") == purpose
            and item.get("recipient") == recipient
        ]
        if len(matches) > 1:
            raise PolicyProviderError("duplicate disclosure policy")
        return matches[0] if matches else None

    def get_consequence_cap(self, consequence_type: str) -> Optional[Mapping[str, Any]]:
        raw = self._load()
        matches = [
            item for item in raw["consequence_caps"]
            if isinstance(item, dict) and item.get("consequence_type") == consequence_type
        ]
        if len(matches) > 1:
            raise PolicyProviderError("duplicate consequence policy")
        return matches[0] if matches else None


def _expiry(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise PolicyProviderError("policy expiry is missing or malformed")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PolicyProviderError("policy expiry is malformed") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PolicyProviderError("policy expiry must include a timezone")
    return parsed.astimezone(timezone.utc)


def _project(value: Any, allowed: frozenset[str]) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _project(item, allowed)
            for key, item in value.items()
            if isinstance(key, str) and key in allowed
        }
    if isinstance(value, list):
        return [_project(item, allowed) for item in value]
    if isinstance(value, tuple):
        return [_project(item, allowed) for item in value]
    return value


def authorize_disclosure(
    provider: Optional[PolicyProvider],
    *,
    purpose: str,
    recipient: str,
    payload: Mapping[str, Any],
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Return a recursively field-projected response or fail closed."""
    if provider is None:
        raise PolicyProviderError("disclosure denied: policy provider is not configured")
    if not isinstance(purpose, str) or not purpose.strip():
        raise PolicyProviderError("disclosure denied: invalid purpose")
    if not isinstance(recipient, str) or not recipient.strip():
        raise PolicyProviderError("disclosure denied: invalid recipient")
    if not isinstance(payload, Mapping):
        raise PolicyProviderError("disclosure denied: payload must be a mapping")
    try:
        grant = provider.get_disclosure_grant(purpose, recipient)
    except Exception as exc:
        raise PolicyProviderError("disclosure denied: policy provider failed") from exc
    if not isinstance(grant, Mapping):
        raise PolicyProviderError("disclosure denied: no applicable grant")
    if grant.get("purpose") != purpose or grant.get("recipient") != recipient:
        raise PolicyProviderError("disclosure denied: purpose or recipient mismatch")
    revoked = grant.get("revoked")
    if type(revoked) is not bool or revoked:
        raise PolicyProviderError("disclosure denied: malformed or revoked grant")
    fields = grant.get("authorized_fields")
    if (
        not isinstance(fields, (list, tuple)) or not fields
        or any(not isinstance(item, str) or not item.strip() for item in fields)
        or len(set(fields)) != len(fields)
    ):
        raise PolicyProviderError("disclosure denied: malformed authorized_fields")
    current = now or datetime.now(timezone.utc)
    if not isinstance(current, datetime) or current.tzinfo is None:
        raise PolicyProviderError("disclosure denied: invalid clock")
    if current.astimezone(timezone.utc) >= _expiry(grant.get("expires_at")):
        raise PolicyProviderError("disclosure denied: grant expired")
    projected = _project(payload, frozenset(fields))
    if not projected:
        raise PolicyProviderError("disclosure denied: no authorized response fields")
    return projected


def testimony_coverage_state(required_topics: Any, covered_topics: Any) -> str:
    """Coverage completeness only; this does not establish truth or source trust."""
    if (
        not isinstance(required_topics, (list, tuple, set, frozenset))
        or not required_topics
        or not isinstance(covered_topics, (list, tuple, set, frozenset))
    ):
        return "INCOMPLETE"
    if any(not isinstance(x, str) or not x.strip() for x in required_topics):
        return "INCOMPLETE"
    if any(not isinstance(x, str) or not x.strip() for x in covered_topics):
        return "INCOMPLETE"
    required = list(required_topics)
    covered = list(covered_topics)
    if len(set(required)) != len(required) or len(set(covered)) != len(covered):
        return "INCOMPLETE"
    return "COMPLETE" if set(required).issubset(set(covered)) else "INCOMPLETE"


# Keep this public helper importable without pytest collecting it as a test.
testimony_coverage_state.__test__ = False


def responsibility_attribution_allowed(
    elements: Any, *, verify_evidence: Any,
) -> bool:
    """Require a host verifier to validate each knowledge/authority/capability/intent ref.

    Caller-supplied verification booleans are deliberately ignored.
    """
    required = ("knowledge", "authority", "capability", "intent")
    if not isinstance(elements, Mapping) or not callable(verify_evidence):
        return False
    for name in required:
        item = elements.get(name)
        if not isinstance(item, Mapping):
            return False
        ref = item.get("evidence_ref")
        if not isinstance(ref, str) or not ref.strip():
            return False
        try:
            if verify_evidence(name, ref) is not True:
                return False
        except Exception:
            return False
    return True

def enforce_consequence_cap(
    provider: Optional[PolicyProvider],
    *,
    consequence_type: str,
    proposed_amount: Any,
) -> None:
    """Raise unless a host policy supplies a valid cap covering the proposal."""
    if provider is None:
        raise PolicyProviderError("consequence denied: policy provider is not configured")
    if not isinstance(consequence_type, str) or not consequence_type.strip():
        raise PolicyProviderError("consequence denied: invalid consequence_type")
    if isinstance(proposed_amount, bool) or not isinstance(proposed_amount, (int, float, Decimal)):
        raise PolicyProviderError("consequence denied: amount must be numeric")
    try:
        amount = Decimal(str(proposed_amount))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise PolicyProviderError("consequence denied: amount is malformed") from exc
    if not amount.is_finite() or amount < 0:
        raise PolicyProviderError("consequence denied: amount must be finite and non-negative")
    try:
        cap = provider.get_consequence_cap(consequence_type)
    except Exception as exc:
        raise PolicyProviderError("consequence denied: policy provider failed") from exc
    if not isinstance(cap, Mapping) or cap.get(
        "consequence_type"
    ) != consequence_type:
        raise PolicyProviderError("consequence denied: no applicable policy")
    maximum_value = cap.get("max_amount")
    if isinstance(maximum_value, bool) or not isinstance(maximum_value, (int, float, Decimal)):
        raise PolicyProviderError("consequence denied: malformed policy cap")
    try:
        maximum = Decimal(str(maximum_value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise PolicyProviderError("consequence denied: malformed policy cap") from exc
    if not maximum.is_finite() or maximum < 0 or amount > maximum:
        raise PolicyProviderError("consequence denied: cap exceeded or malformed")
