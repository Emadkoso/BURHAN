# Evidence Source Connectors v1

## Included adapters

### Document and payload extraction

`burhan.evidence_extractors.extract_text` converts already-acquired bytes into deterministic text for:

- UTF-8 plain text, Markdown, and CSV.
- JSON and `+json` media types, canonicalized with sorted keys and compact separators.
- PDF using optional `pypdf`.
- DOCX using optional `python-docx`, after ZIP entry-count, expanded-size, and compression-ratio checks.

The extractor enforces input-byte and output-character limits. JSON duplicate keys and non-finite numeric values are rejected. Encrypted PDFs and PDFs above the page limit are rejected. The DOCX reader rejects malformed packages and suspicious ZIP expansion.

### HTTPS JSON API source

`HTTPJSONSourceConnector` fetches JSON only from exact, host-configured HTTPS allowlists. It uses TLS verification, disables environment proxy inheritance and redirects, rejects URL credentials, IP literals and non-default ports, checks the response media type, and enforces both declared and streamed response-size limits.

The connector accepts host-injected request headers, so API credentials remain in host memory and are not written to evidence records. The stored source URI omits query strings and fragments. The deterministic source-event ID hashes the full request URL and response bytes, so query parameters can distinguish API requests without being persisted in plaintext.

## End-to-end usage

1. Construct `HTTPJSONSourceConnector` with a stable `source_id`, exact `allowed_hosts`, and host-held headers.
2. Call `fetch(url)` to receive `EvidenceSourcePayload(raw_bytes, source)`.
3. Pass the payload to `EvidenceIngestionGateway.ingest`, using `extract_text` as its `content_extractor`.
4. The host's `source_authenticator` must independently authenticate the configured source ID. A successful HTTP response alone is not proof of publisher identity.
5. The gateway verifies the cited span against extracted text, signs byte and extracted-text hashes plus provenance, and persists the record. Existing SQLite replay prevention and native verifier/resolver paths remain in force.

Example:

```python
from burhan import (
    EvidenceIngestionGateway,
    HTTPJSONSourceConnector,
    SQLiteEvidenceStore,
    extract_text,
)

connector = HTTPJSONSourceConnector(
    source_id="publisher-api",
    allowed_hosts={"api.publisher.example"},
    headers={"Authorization": load_secret_from_host()},
)
payload = connector.fetch("https://api.publisher.example/v1/policy")

gateway = EvidenceIngestionGateway(
    store=SQLiteEvidenceStore("/var/lib/burhan/evidence.sqlite3"),
    issuer_key_id="publisher-ingest-v1",
    signing_key=load_issuer_key_from_host(),
    source_authenticator=authenticate_publisher_source,
    content_extractor=extract_text,
)
gateway.ingest(
    payload.raw_bytes,
    evidence_id="policy-2026-01",
    premise_id="returns-policy",
    source=payload.source,
    evidence_span='"status":"active"',
    scope=["returns"],
    polarity="support",
    expires_at="2027-01-01T00:00:00Z",
)
```

The example values are illustrative; issuer keys, source authentication, evidence IDs, policy scopes, and expiry must be supplied by the deploying host.

## Security limits

- Exact hostname allowlisting is a necessary guard, not a complete network sandbox. Production deployments must enforce outbound network egress controls and protect against DNS rebinding/compromised allowlisted hosts.
- Redirects are rejected rather than followed. API endpoints that require redirects must be handled by a separately reviewed host policy.
- API JSON is parsed by the shared extractor after retrieval. The connector does not infer the truth of a returned claim.
- PDF and DOCX parsing runs in-process. For hostile or untrusted documents, run extraction in a separately sandboxed process/container with OS-level CPU, memory, filesystem, and network restrictions.
- PDF text extraction does not perform OCR. Image-only PDFs fail closed as having no extractable text.
- DOCX extraction covers body paragraphs and tables; it does not claim complete extraction of every Word feature, embedded object, comment, or tracked-change representation.
- HMAC authenticates the host issuer's signed metadata, not the truth of the source statement or the legal authority of the publisher.
- Optional dependencies preserve BURHAN's zero-dependency core. Install with `pip install 'burhan[ingestion]'` to enable HTTP, PDF, and DOCX support.
