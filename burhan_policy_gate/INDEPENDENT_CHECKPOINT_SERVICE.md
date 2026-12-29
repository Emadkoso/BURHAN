# Independent Checkpoint Service (reference implementation)

This service implements the server side of the wire contract used by
`policy_gate.https_anchor.HTTPSCheckpointAnchor`.

It is a **reference service**, not a hosted or production-operated anchor.
Running it on the same machine, account, database host, or operator boundary as
the Policy Gate does not protect against compromise of that boundary.

## Properties implemented

- Python standard library only; SQLite WAL with `synchronous=FULL`.
- One bearer token per tenant; tokens must be at least 32 UTF-8 bytes and
  unique. The tenant identity is derived only from the authenticated token,
  never from request JSON or the URL.
- Every read and write is authenticated. A tenant sees another tenant's
  store as not found.
- Atomic compare-and-set under `BEGIN IMMEDIATE`; stale expected sequence,
  rollback, and same-sequence/different-hash writes return HTTP 409.
- Same-sequence/same-head retries are idempotent and return the original
  stored checkpoint.
- Append-only checkpoint history enforced by SQLite update/delete triggers.
- Bounded JSON request body (64 KiB), strict JSON content type, finite SQLite
  busy timeout, constant-time token comparison, sanitized errors, and no
  request/header logging.
- Restart durability and concurrent-writer behavior covered by real loopback
  HTTP integration tests against a temporary SQLite database.

## Run

From the repository root:

```sh
export PYTHONPATH="$PWD/burhan_policy_gate:$PWD"
export BURHAN_CHECKPOINT_DB="$PWD/var/checkpoints.sqlite3"
export BURHAN_CHECKPOINT_TENANT_TOKENS_JSON='{"tenant-a":"replace-with-a-unique-random-secret-of-at-least-32-bytes","tenant-b":"another-unique-random-secret-of-at-least-32-bytes"}'
python -m policy_gate.checkpoint_service
```

The service binds only to loopback on `127.0.0.1:8081`. Configure TLS at a
separately managed reverse proxy and expose only the HTTPS proxy endpoint to
clients. The service intentionally refuses non-loopback binding; it does not
implement TLS itself.

The JSON environment variable contains secrets. Provision it through a secret
manager or protected service environment; do not commit it, print it, or put
it in shell history in a shared environment. Rotate tenant tokens by replacing
the configured value and restarting the service. This reference implementation
does not include an online token-rotation API.

## Wire contract

- `GET /v1/checkpoints/{URL-encoded-store-id}`
  - 200: checkpoint JSON
  - 404: no checkpoint for this tenant/store
  - 401: missing or invalid bearer token
- `POST /v1/checkpoints/{URL-encoded-store-id}`
  - `Content-Type: application/json`
  - Body: `{"expected_sequence": null-or-integer, "checkpoint": {...}}`
  - 200: `{"checkpoint": {...}}`
  - 409: atomic CAS conflict
  - 400/413/415: invalid request, oversized body, or wrong content type

The checkpoint schema is `burhan.receipt-checkpoint.v1`. The service validates
store identity, nonnegative integer sequence, `receipt_count == sequence`,
64-character lowercase SHA-256 head hash, and non-empty bounded `anchored_at`.
For the initial publication, expected_sequence must be null. Later writes must
supply the exact current sequence. Sequence may advance by more than one because
the client may anchor a ledger after multiple receipts have been added; it may
never decrease.

## Validation

```sh
PYTHONPATH="$PWD/burhan_policy_gate:$PWD" python -m unittest \
  burhan_policy_gate.tests.test_checkpoint_service -v
```

Tests use a real local HTTP listener and temporary SQLite files, including a
two-writer race, restart durability, tenant isolation, stale CAS, rollback,
idempotent retry, invalid payloads, and request-size limits. They do not test
public internet exposure, TLS proxy configuration, cloud disk durability,
backups, rate limiting, penetration resistance, or multi-region behavior.

## Deployment gates before production

1. Deploy the anchor in a separate cloud account or host with separate
   administrative credentials and storage from Policy Gate.
2. Terminate TLS with modern configuration; verify certificate renewal,
   hostname validation, proxy header handling, and network access controls.
3. Use a secret manager and per-tenant random tokens; define rotation and
   revocation procedures.
4. Configure encrypted storage, access-restricted backups, restore drills,
   disk monitoring, rate limits, and operational alerting.
5. Perform independent security review and test the actual deployed HTTPS
   endpoint with the production client.
6. Define retention, tenant offboarding, incident response, and recovery-point
   objectives.

SQLite triggers protect against accidental in-process mutation, not a privileged
operator who can rewrite the database file or drop triggers. A single SQLite
file is not a distributed consensus system or a multi-region high-availability
database. The external anchor authenticates what its operator stored; it does
not prove that the original receipt contents were true, that the issuer was
honest, or that a refund was executed exactly once.
