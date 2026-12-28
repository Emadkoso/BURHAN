# Evidence Source-to-Registry Pipeline v1

## Purpose

`EvidenceSourceIngestionPipeline` connects an already configured source connector to the existing `EvidenceIngestionGateway`. It removes application-level glue code without changing the native Warrant, EBI, GATE, UDT, evidence resolver, or SQLite registry contracts.

## Host configuration

1. Configure `HTTPJSONSourceConnector` with an exact HTTPS host allowlist, host-held credentials, timeout, response-size limit, and a transport appropriate to the deployment.
2. Configure `EvidenceIngestionGateway` with the host's independent source-authentication callback, trusted extractor (normally `extract_text`), issuer key ID, and secret key.
3. Construct `EvidenceSourceIngestionPipeline(connector=..., gateway=...)`.
4. Call `ingest_url` with the requested evidence span, scope, polarity, expiry, and host-assigned evidence/premise IDs.
5. Pass the resulting evidence ID through the existing resolver and native verification path.

## Fail-closed behavior

- Connector exceptions propagate; no registry write is attempted after a failed fetch.
- Only an `EvidenceSourcePayload` with non-empty bytes and mapping metadata is accepted.
- The gateway still independently authenticates the source ID, extracts content, checks the exact cited span, signs provenance and hashes, and persists atomically.
- The pipeline result contains metadata and digests, never the fetched raw bytes.
- Invalid source authentication, extraction, signature creation, duplicate event IDs, and persistence errors abort the operation.

## Limits

This is an orchestration API, not a crawler, scheduler, source-discovery engine, or semantic truth verifier. The HTTP connector remains restricted to configured HTTPS JSON hosts. PDF and DOCX extraction are available through the existing `extract_text` callback when the host supplies their bytes and authenticated source metadata. PDF/DOCX parsing runs in-process; hostile-document deployments should isolate parsing at the OS/container boundary. DNS/egress policy must be enforced by the deployment host; an allowlist string alone is not a network sandbox. HMAC authenticates the issuer's record, not the truth or legal authority of a claim.
