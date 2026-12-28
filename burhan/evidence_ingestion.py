"""Host-controlled ingestion gateway for byte-backed evidence.

The gateway never downloads URLs, trusts worker-supplied verification flags,
or accepts signing keys from request data. Hosts provide source-authentication
and content-extraction callbacks and keep issuer keys outside the repository.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Mapping, Optional

from burhan_warrant.evidence_attestation import sign_evidence_registry_record
from .evidence_store import SQLiteEvidenceStore


class EvidenceIngestionError(ValueError):
    "Raised when source identity, content, or ingestion metadata is invalid."


class EvidenceIngestionGateway:
    """Authenticate a source, extract supplied bytes, attest, and persist evidence.

    source_authenticator is trusted host code. It receives a copied source
    descriptor and must return a mapping with authenticated=True and the
    matching source_id only after checking the source through host policy.
    content_extractor is trusted host code that extracts text from supplied
    bytes; this class does not fetch URLs or parse arbitrary paths.
    """

    def __init__(
        self,
        *,
        store: SQLiteEvidenceStore,
        issuer_key_id: str,
        signing_key: Any,
        source_authenticator: Callable[[Mapping[str, Any]], Mapping[str, Any]],
        content_extractor: Callable[[bytes, str], str],
        max_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        if not isinstance(store, SQLiteEvidenceStore):
            raise TypeError("store must be a host-owned SQLiteEvidenceStore")
        if not isinstance(issuer_key_id, str) or not issuer_key_id.strip():
            raise ValueError("issuer_key_id is required")
        if not callable(source_authenticator) or not callable(content_extractor):
            raise TypeError("trusted source_authenticator and content_extractor callbacks are required")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if not isinstance(signing_key, (str, bytes)) or not signing_key:
            raise ValueError("a non-empty host signing key is required")
        self.store = store
        self.issuer_key_id = issuer_key_id
        self._signing_key = signing_key
        self._authenticate = source_authenticator
        self._extract = content_extractor
        self.max_bytes = max_bytes

    @staticmethod
    def _timestamp(value: Any, field: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise EvidenceIngestionError(field + " must be an ISO-8601 timestamp")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise EvidenceIngestionError(field + " must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise EvidenceIngestionError(field + " must include a timezone")
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    def ingest(
        self,
        raw_bytes: bytes,
        *,
        evidence_id: str,
        premise_id: str,
        source: Mapping[str, Any],
        evidence_span: str,
        scope: list,
        polarity: str,
        expires_at: str,
        context_binding: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(raw_bytes, bytes) or not raw_bytes:
            raise EvidenceIngestionError("raw_bytes must be non-empty bytes")
        if len(raw_bytes) > self.max_bytes:
            raise EvidenceIngestionError("source content exceeds configured max_bytes")
        for field, value in (("evidence_id", evidence_id), ("premise_id", premise_id)):
            if not isinstance(value, str) or not value.strip():
                raise EvidenceIngestionError(field + " is required")
        if not isinstance(source, Mapping):
            raise EvidenceIngestionError("source descriptor must be a mapping")
        source_data = dict(source)
        required_source = ("source_id", "source_event_id", "source_uri", "media_type")
        if any(not isinstance(source_data.get(k), str) or not source_data[k].strip() for k in required_source):
            raise EvidenceIngestionError("source descriptor requires source_id, source_event_id, source_uri, and media_type")
        if not isinstance(evidence_span, str) or not evidence_span.strip():
            raise EvidenceIngestionError("evidence_span is required")
        if not isinstance(scope, list) or not scope or any(not isinstance(x, str) or not x.strip() for x in scope):
            raise EvidenceIngestionError("scope must be a non-empty list of non-empty strings")
        if len(set(scope)) != len(scope):
            raise EvidenceIngestionError("scope values must be unique")
        if polarity not in ("support", "refute", "neutral"):
            raise EvidenceIngestionError("polarity must be support, refute, or neutral")
        issued_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        expiry = self._timestamp(expires_at, "expires_at")
        if datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= datetime.fromisoformat(issued_at.replace("Z", "+00:00")):
            raise EvidenceIngestionError("expires_at must be later than ingestion time")

        try:
            auth = self._authenticate(dict(source_data))
        except Exception as exc:
            raise EvidenceIngestionError("trusted source authentication failed") from exc
        if not isinstance(auth, Mapping) or auth.get("authenticated") is not True:
            raise EvidenceIngestionError("source identity was not authenticated")
        if auth.get("source_id") != source_data["source_id"]:
            raise EvidenceIngestionError("authenticated source identity does not match source descriptor")

        try:
            extracted = self._extract(raw_bytes, source_data["media_type"])
        except Exception as exc:
            raise EvidenceIngestionError("trusted content extraction failed") from exc
        if not isinstance(extracted, str) or not extracted.strip():
            raise EvidenceIngestionError("content extractor returned no text")
        if evidence_span not in extracted:
            raise EvidenceIngestionError("evidence_span is not present in extracted source content")

        content_hash = hashlib.sha256(raw_bytes).hexdigest()
        extracted_hash = hashlib.sha256(extracted.encode("utf-8")).hexdigest()
        record = {
            "evidence_id": evidence_id,
            "premise_id": premise_id,
            "source_id": source_data["source_id"],
            "evidence_span": evidence_span,
            "verified": True,
            "source_authenticated": True,
            "content_verified": True,
            "scope": sorted(scope),
            "polarity": polarity,
            "context_binding": dict(context_binding) if context_binding is not None else None,
            "issued_at": issued_at,
            "expires_at": expiry,
            "source_event_id": source_data["source_event_id"],
            "source_uri": source_data["source_uri"],
            "media_type": source_data["media_type"],
            "content_sha256": content_hash,
            "extracted_text_sha256": extracted_hash,
            "raw_size_bytes": len(raw_bytes),
            "ingestion_method": "host_callback_v1",
        }
        signed = sign_evidence_registry_record(
            record, issuer_key_id=self.issuer_key_id, signing_key=self._signing_key
        )
        stored = self.store.register_signed_record(signed)
        return {
            "evidence_id": evidence_id,
            "premise_id": premise_id,
            "source_id": source_data["source_id"],
            "source_event_id": source_data["source_event_id"],
            "content_sha256": content_hash,
            "extracted_text_sha256": extracted_hash,
            "record_hash": stored["record_hash"],
            "created_at": stored["created_at"],
            "signed": True,
            "persisted": True,
        }
