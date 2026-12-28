# HTTPS document sources
HTTPDocumentSourceConnector fetches PDF and DOCX using the same host-controlled configuration as HTTPJSONSourceConnector. Pass it to EvidenceSourceIngestionPipeline with a host-owned gateway and extract_text.

Only exact allowlisted HTTPS hosts on port 443 are accepted. Redirects, URL credentials, fragments, IP literals, unexpected media types, oversized responses and mismatched file signatures are rejected. Query strings and credentials are not included in provenance. Event IDs bind the URL and content, so changed bytes yield a different event ID; this is not a persistent version history.

The host must independently authenticate source metadata and configure issuer keys. Hostname allowlisting does not prevent DNS rebinding or SSRF through a compromised allowed host: enforce destination IP validation and egress policy at the transport or network boundary. The connector does not implement DNS pinning. Use isolated parsing for hostile documents. File signatures are format checks, not proof of authenticity or safety. HMAC authenticates the issuer's record, not the truth of its contents.
