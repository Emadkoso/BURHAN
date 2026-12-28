"""Host-controlled HTTPS document retrieval; no redirects or ambient credentials."""
from __future__ import annotations

import hashlib
from .evidence_sources import HTTPJSONSourceConnector, EvidenceSourceError, EvidenceSourcePayload


class HTTPDocumentSourceConnector(HTTPJSONSourceConnector):
    """Fetch PDF/DOCX through an exact-host allowlist.

    A deployment must enforce network egress and DNS rebinding protection at
    the transport/network boundary. Hostname validation alone is not a sandbox.
    """
    MEDIA_TYPES = frozenset((
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ))

    def fetch(self, url: str) -> EvidenceSourcePayload:
        _, canonical_uri = self._validate_url(url)
        try:
            import httpx
        except ImportError as exc:
            raise EvidenceSourceError("Document retrieval requires the optional ingestion dependencies") from exc
        factory = self._client_factory or httpx.Client
        try:
            with factory(timeout=self.timeout_seconds, follow_redirects=False, trust_env=False) as client:
                with client.stream("GET", url, headers=dict(self._headers)) as response:
                    if response.status_code != 200:
                        raise EvidenceSourceError("Document returned HTTP status " + str(response.status_code))
                    if (response.url.host or "").lower().rstrip(".") not in self.allowed_hosts:
                        raise EvidenceSourceError("Document response host escaped the allowlist")
                    media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if media_type not in self.MEDIA_TYPES:
                        raise EvidenceSourceError("Unsupported document media type")
                    declared = response.headers.get("content-length")
                    if declared is not None:
                        try:
                            size = int(declared)
                        except ValueError as exc:
                            raise EvidenceSourceError("Invalid document Content-Length") from exc
                        if size < 0 or size > self.max_bytes:
                            raise EvidenceSourceError("Document exceeds configured byte limit")
                    chunks, total = [], 0
                    for chunk in response.iter_bytes():
                        total += len(chunk)
                        if total > self.max_bytes:
                            raise EvidenceSourceError("Document exceeds configured byte limit")
                        chunks.append(chunk)
                    raw = b"".join(chunks)
        except EvidenceSourceError:
            raise
        except Exception as exc:
            raise EvidenceSourceError("HTTPS document retrieval failed") from exc
        if not raw:
            raise EvidenceSourceError("Empty document")
        if media_type == "application/pdf" and not raw.startswith(b"%PDF-"):
            raise EvidenceSourceError("Invalid PDF signature")
        if media_type != "application/pdf" and not raw.startswith(b"PK\\x03\\x04"):
            raise EvidenceSourceError("Invalid DOCX signature")
        # Bind event identity to URL (including query) and content without
        # persisting query parameters or credentials.
        digest = hashlib.sha256(url.encode("utf-8") + b"\\0" + raw).hexdigest()
        return EvidenceSourcePayload(raw, {
            "source_id": self.source_id,
            "source_event_id": "sha256:" + digest,
            "source_uri": canonical_uri,
            "media_type": media_type,
        })
