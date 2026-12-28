# Evidence Ingestion Gateway v1

## Trust boundary

`EvidenceIngestionGateway` is a host-side ingestion boundary. It accepts bytes already supplied by the host application; it does not fetch URLs, open arbitrary paths, or accept worker-provided evidence references as content. The host injects:

- A source-authentication callback that verifies the source using an independently configured trust policy and returns the authenticated source ID.
- A content-extraction callback that extracts text from the supplied bytes and declared media type.
- An issuer key and key ID held outside the repository.

The gateway checks that the requested evidence span is present in extracted text, records SHA-256 digests of both original bytes and extracted text, attaches source-event identity and timestamps, signs the complete provenance metadata, and persists the signed record through `SQLiteEvidenceStore`.

## Replay and persistence

The evidence store maintains a unique source-event index. Registration of the evidence record and its source-event ID occurs in one SQLite transaction. A repeated source-event ID is rejected even if the caller proposes a different evidence ID. Existing records without source-event IDs remain readable.

## Security properties and limits

- The signature covers the byte digest, extracted-text digest, source URI, media type, source-event ID, expiry, and ingestion method.
- Source authentication is only as strong as the host callback and its trust anchors. A URI string is provenance metadata, not proof that a remote server was contacted.
- Content extraction is only as reliable as the host-supplied extractor. The gateway does not itself validate PDF/DOCX parsing or semantic truth.
- HMAC authenticates a record under a shared issuer key; it does not prove the claim true or establish legal authority.
- SQLite replay protection is local to this database. It is not distributed replay protection across independent databases or hosts.
- SQLite record digests and unique indexes do not provide protection against a privileged actor rewriting the full database.
- The gateway does not autonomously crawl external sources, execute consequential actions, or provide a cloud KMS.

## Minimal host setup

Create the SQLite store, configure the source-authentication callback and extractor in trusted host code, then construct the gateway with a key loaded from a secret manager or protected environment. Call `ingest(raw_bytes, ...)` only after the host has obtained the bytes and established the source identity. Pass the resulting evidence ID to the existing resolver; the resolver and native Warrant/EBI/GATE/UDT verification path remain the decision boundary.
