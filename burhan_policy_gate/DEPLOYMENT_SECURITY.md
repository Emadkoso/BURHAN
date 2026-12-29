# Policy Gate deployment security baseline

This document describes the deployment boundary added in Policy Gate 0.2.0.
It is a baseline hardening measure, not an independent security audit or a
claim of production certification.

## Network binding

- The default bind address remains loopback (127.0.0.1).
- Binding to a non-loopback address (including Docker's default 0.0.0.0)
  requires BURHAN_POLICY_GATE_API_TOKEN.
- The token must contain at least 32 UTF-8 bytes.
- Send it as Authorization: Bearer TOKEN on POST /decide, POST /demo/run,
  and GET /receipt/{receipt_id}.
- Token comparison uses hmac.compare_digest.
- GET /health and GET /domains remain unauthenticated and must not return
  secrets. Put the service behind a TLS-terminating reverse proxy when
  accessed over a network; this stdlib server does not implement TLS.

Example (generate and keep the value in a secret manager; do not commit it):

    export BURHAN_POLICY_GATE_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
    export BURHAN_ATTESTATION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
    export BURHAN_EVIDENCE_ISSUER_KEYS_JSON='{"merchant-policy":"<separately-provisioned-issuer-key>"}'
    export BURHAN_POLICY_GATE_HOST=0.0.0.0
    python -m policy_gate.server

Do not reuse the API token, receipt-attestation secret, or evidence-issuer
keys. Provision issuer keys out of band and rotate them under a documented
operational procedure.

## Demo boundary

The synthetic POST /demo/run endpoint is enabled only when the server binds
to loopback. It is not exposed on non-loopback deployments. Demo evidence is
synthetic and must never be represented as merchant evidence.

## Remaining controls

This change does not provide user identities, per-tenant authorization,
per-merchant key isolation, rate limiting, request quotas, TLS termination,
external immutable checkpoints, backup/restore qualification, secret rotation,
or an independent penetration test. Use a TLS reverse proxy and network
controls; do not expose the service directly to the public internet.

The SQLite append-only triggers and receipt HMAC do not prevent a privileged
host operator from replacing the database or truncating the final records.
External checkpoint anchoring remains necessary for reliable tail-truncation
detection.
