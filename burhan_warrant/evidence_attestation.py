"""Independent verification for evidence-registry records consumed by GATE.

Trust anchors are provisioned to the verifier out-of-band. A JSON field such as
verified=true is a claim, not an attestation. HMAC is used here for controlled
deployments with shared issuer keys; production deployments may inject an
asymmetric verifier backed by their key-management infrastructure.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple

ATTESTATION_SCHEMA = "burhan.evidence-attestation.v1"


def _canonical_json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _key_bytes(value: Any) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    raise TypeError("issuer key must be bytes or str")


def attestation_payload(record: Mapping[str, Any]) -> Dict[str, Any]:
    evidence_span = record.get("evidence_span")
    issuer_key_id = record.get("issuer_key_id")
    if not isinstance(evidence_span, str) or not evidence_span.strip():
        raise ValueError("evidence_span must be a non-empty string")
    if not isinstance(issuer_key_id, str) or not issuer_key_id.strip():
        raise ValueError("issuer_key_id must be a non-empty string")
    return {
        "schema": ATTESTATION_SCHEMA,
        "evidence_id": record.get("evidence_id"),
        "premise_id": record.get("premise_id"),
        "source_id": record.get("source_id"),
        "evidence_span_sha256": hashlib.sha256(evidence_span.encode("utf-8")).hexdigest(),
        "verified": record.get("verified"),
        "issuer_key_id": issuer_key_id,
    }


def sign_evidence_registry_record(record: Mapping[str, Any], *, issuer_key_id: str, signing_key: Any) -> Dict[str, Any]:
    """Issuer-side helper. signing_key must never come from model-generated JSON."""
    signed = dict(record)
    signed["issuer_key_id"] = issuer_key_id
    signed["signature"] = hmac.new(_key_bytes(signing_key), _canonical_json(attestation_payload(signed)), hashlib.sha256).hexdigest()
    return signed


@dataclass(frozen=True)
class EvidenceVerificationReport:
    valid: bool
    verified_evidence_ids: Tuple[str, ...]
    reasons: Tuple[str, ...]


class HMACEvidenceRegistryVerifier:
    """Verify attestations against trusted issuer keys configured by the host."""

    def __init__(self, trusted_issuer_keys: Mapping[str, Any], *, revoked_evidence_ids: Optional[Iterable[str]] = None) -> None:
        if not isinstance(trusted_issuer_keys, Mapping) or not trusted_issuer_keys:
            raise ValueError("at least one out-of-band trusted issuer key is required")
        self._keys = {
            key_id: _key_bytes(key)
            for key_id, key in trusted_issuer_keys.items()
            if isinstance(key_id, str) and key_id.strip()
        }
        if not self._keys:
            raise ValueError("trusted issuer key IDs must be non-empty strings")
        self._revoked = frozenset(str(item) for item in (revoked_evidence_ids or ()))

    def verify_request(self, request: Mapping[str, Any]) -> EvidenceVerificationReport:
        reasons = []
        verified_ids = []
        premises = request.get("premises")
        registry = request.get("evidence_registry", [])
        if not isinstance(premises, list) or not isinstance(registry, list):
            return EvidenceVerificationReport(False, (), ("INVALID_REQUEST_SHAPE",))

        verified_premises = [
            p for p in premises
            if isinstance(p, Mapping) and p.get("verified") is True
        ]
        if not verified_premises:
            return EvidenceVerificationReport(True, (), ())

        seen_ids = set()
        for premise in verified_premises:
            premise_id = premise.get("premise_id")
            matches = [
                item for item in registry
                if isinstance(item, Mapping) and item.get("premise_id") == premise_id
            ]
            if len(matches) != 1:
                reasons.append("EVIDENCE_RECORD_MISSING_OR_AMBIGUOUS:" + str(premise_id))
                continue
            record = matches[0]
            evidence_id = record.get("evidence_id")
            if not isinstance(evidence_id, str) or not evidence_id.strip():
                reasons.append("EVIDENCE_ID_MISSING:" + str(premise_id))
                continue
            if evidence_id in seen_ids:
                reasons.append("DUPLICATE_EVIDENCE_ID:" + evidence_id)
                continue
            seen_ids.add(evidence_id)
            if evidence_id in self._revoked:
                reasons.append("EVIDENCE_REVOKED:" + evidence_id)
                continue
            if record.get("verified") is not True:
                reasons.append("EVIDENCE_NOT_VERIFIED:" + evidence_id)
                continue
            if record.get("source_id") != premise.get("source_id"):
                reasons.append("EVIDENCE_SOURCE_MISMATCH:" + evidence_id)
                continue
            premise_span = premise.get("evidence_span")
            if premise_span is not None and premise_span != record.get("evidence_span"):
                reasons.append("EVIDENCE_SPAN_MISMATCH:" + evidence_id)
                continue
            issuer_key_id = record.get("issuer_key_id")
            key = self._keys.get(issuer_key_id) if isinstance(issuer_key_id, str) else None
            if key is None:
                reasons.append("UNTRUSTED_ISSUER:" + evidence_id)
                continue
            signature = record.get("signature")
            if not isinstance(signature, str) or len(signature) != 64:
                reasons.append("SIGNATURE_MISSING_OR_MALFORMED:" + evidence_id)
                continue
            try:
                payload = attestation_payload(record)
            except (TypeError, ValueError):
                reasons.append("ATTESTATION_PAYLOAD_INVALID:" + evidence_id)
                continue
            expected = hmac.new(key, _canonical_json(payload), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(signature, expected):
                reasons.append("SIGNATURE_INVALID:" + evidence_id)
                continue
            verified_ids.append(evidence_id)

        return EvidenceVerificationReport(
            not reasons and len(verified_ids) == len(verified_premises),
            tuple(sorted(verified_ids)),
            tuple(reasons),
        )
