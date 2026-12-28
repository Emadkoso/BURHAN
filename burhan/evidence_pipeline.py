"""Host-orchestrated source retrieval to signed evidence registry pipeline."""
from __future__ import annotations

from typing import Any, Mapping, Optional

from .evidence_ingestion import EvidenceIngestionGateway
from .evidence_sources import EvidenceSourcePayload


class EvidencePipelineError(ValueError):
    """Raised when a source connector returns an invalid ingestion payload."""


class EvidenceSourceIngestionPipeline:
    """Connect a trusted source connector to the existing evidence gateway.

    The connector is host-configured (allowlists, credentials, transport and
    limits); the gateway independently authenticates source metadata and
    extracts/verifies the requested span before signing and persisting it.
    This orchestration layer never decides claim truth or source authority.
    """

    def __init__(self, *, connector: Any, gateway: EvidenceIngestionGateway) -> None:
        fetch = getattr(connector, "fetch", None)
        if not callable(fetch):
            raise TypeError("connector must provide a callable fetch(url) method")
        if not isinstance(gateway, EvidenceIngestionGateway):
            raise TypeError("gateway must be a host-owned EvidenceIngestionGateway")
        self._connector = connector
        self._gateway = gateway

    def ingest_url(
        self,
        url: str,
        *,
        evidence_id: str,
        premise_id: str,
        evidence_span: str,
        scope: list,
        polarity: str,
        expires_at: str,
        context_binding: Optional[Mapping[str, Any]] = None,
    ):
        """Fetch one allowlisted source and pass its bytes through the gateway.

        Raw bytes are not returned or copied into the result. Any fetch,
        authentication, extraction, signature, or persistence failure aborts
        the operation and is propagated to the host caller.
        """
        payload = self._connector.fetch(url)
        if not isinstance(payload, EvidenceSourcePayload):
            raise EvidencePipelineError("connector must return EvidenceSourcePayload")
        if not isinstance(payload.raw_bytes, bytes) or not payload.raw_bytes:
            raise EvidencePipelineError("connector returned empty or invalid source bytes")
        if not isinstance(payload.source, Mapping):
            raise EvidencePipelineError("connector returned invalid source metadata")

        result = self._gateway.ingest(
            payload.raw_bytes,
            evidence_id=evidence_id,
            premise_id=premise_id,
            source=payload.source,
            evidence_span=evidence_span,
            scope=scope,
            polarity=polarity,
            expires_at=expires_at,
            context_binding=context_binding,
        )
        return {
            "evidence_id": result["evidence_id"],
            "premise_id": result["premise_id"],
            "source_id": result["source_id"],
            "source_event_id": result["source_event_id"],
            "source_uri": payload.source["source_uri"],
            "media_type": payload.source["media_type"],
            "content_sha256": result["content_sha256"],
            "extracted_text_sha256": result["extracted_text_sha256"],
            "record_hash": result["record_hash"],
            "created_at": result["created_at"],
            "signed": result["signed"],
            "persisted": result["persisted"],
        }
