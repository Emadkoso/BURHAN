# BURHAN Evidence & Decision Gate — Versioned Policy Packs

A stdlib-only HTTP adapter for deterministic evidence and policy checks across refunds, legal-compliance, medical-research, and custom domains. Versioned packs are declarative adapters over the repository's real Warrant, EBI, GATE, and UDT interfaces; they do not replace or merge native engine enums.

## Runtime

Python 3.9+; no third-party Python dependencies.

Set two distinct trust configurations:

- `BURHAN_EVIDENCE_ISSUER_KEYS_JSON`: JSON object mapping trusted evidence issuer IDs to shared HMAC keys. This is passed to the existing `HMACEvidenceRegistryVerifier`; keys must be provisioned out of band and never supplied in request JSON.
- `BURHAN_ATTESTATION_SECRET`: separate secret for signing stored decision receipts. At least 32 UTF-8 bytes. It is not an evidence-issuer key.

The receipt key can be generated ephemerally only when both `BURHAN_ENV=local` (or `test`/`demo`) and `BURHAN_ALLOW_EPHEMERAL_SECRET=1` are explicitly set. This is suitable only for local demos/tests; receipts signed with a random key cannot be verified after process restart. Normal mode fails closed if the receipt secret is missing or too short.

## Run locally

From the repository root:

~~~sh
export PYTHONPATH="$PWD/burhan_policy_gate:$PWD"
export BURHAN_ATTESTATION_SECRET='replace-with-a-random-secret-of-at-least-32-bytes'
export BURHAN_EVIDENCE_ISSUER_KEYS_JSON='{"merchant-policy":"replace-with-out-of-band-issuer-secret"}'
python -m policy_gate.server
~~~

The API listens on `127.0.0.1:8080` by default; open the interactive manager demo at `http://localhost:8080/`. Configure `BURHAN_POLICY_GATE_HOST`, `BURHAN_POLICY_GATE_PORT`, and `BURHAN_POLICY_GATE_DB` to change the bind address, port, and SQLite file.

## API

- `GET /health`: service version, policy version, and SQLite WAL health.
- `GET /domains`: available policy packs, versions, descriptions, disclaimers, scenario keys, and native ABI value sets.
- `POST /decide`: JSON object with `request_id`, optional `domain` (defaults to `refunds`), optional `policy_version`, a structured `case`, a real Warrant v1 `warrant_request`, and an EBI `ebi_transition` object using native field names in `ebi_v01/spec.py`. Refund `request_type` values remain `refund`/`return`/`dispute`; non-refund packs require a non-empty domain-specific request type.
- `POST /demo/run`: accepts a domain (`refunds`, `legal_compliance`, `medical_research`, or `custom`) and scenario (`allow`, `conflict`, `unknown`, or `tampered`). Evidence is signed server-side; browser code never receives signing secrets.
- `GET /receipt/{receipt_id}`: stored receipt plus `integrity_valid`; unknown IDs return 404.

### curl examples

~~~sh
curl -i http://127.0.0.1:8080/health

curl -s -X POST http://127.0.0.1:8080/decide \
  -H 'Content-Type: application/json' \
  --data-binary @request.json | tee response.json

RECEIPT_ID=$(python3 -c 'import json; print(json.load(open("response.json"))["receipt_id"])')
curl -i "http://127.0.0.1:8080/receipt/$RECEIPT_ID"
~~~

The request file must contain the complete Warrant and EBI structures described below; empty placeholder objects are rejected with HTTP 400.

The Warrant request must use `schema_version: "warrant.v1"`, non-empty premises, and the actual Warrant ABI fields. Each signed evidence record must include a `context_binding` matching the case request type, transaction ID, and policy ID; the adapter injects the same binding into the Warrant decision before the existing verifier runs. The EBI transition must provide `transition_id`, `boundary_level`, `input_claims`, and `output_claim`. EBI claim enum values are validated by the real EBI engine, not by a parallel product enum.

The response and signed receipt include `domain` and `policy_version` so the selected pack is part of the audit trail. Legal and medical disclaimers are returned by `/domains` and `/demo/run` and shown in the UI. The legal pack is decision-support / contract policy check only, NOT legal advice. The medical pack is a research evidence consistency check only, NOT clinical diagnosis or medical advice.

The response distinguishes:
- HTTP/product `decision`: `ALLOW` or `BLOCK`;
- `gate_outcome`: one of the native GATE outcomes `ALLOW`, `REQUIRE_DISCLOSURE`, `ESCALATE_REVIEW`, `BLOCK`;
- Warrant upstream truth: `OK`, `UNKNOWN`, `CONTESTED`;
- EBI epistemic state and conflict state: `unknown` and `contested` remain separate;
- EBI decision verdict: `PERMITTED`, `RESTRICTED`, `PROHIBITED`, or `UNDETERMINED`.

A Warrant upstream UNKNOWN/CONTESTED or an EBI unknown/contested claim is logged and short-circuited before GATE. Otherwise GATE receives the original Warrant request and EBI transition, plus the host-configured evidence verifier. Invalid or missing evidence signatures are hard-blocked by GATE.

## Attestation and replay boundaries

The evidence registry HMAC is verified by `burhan_warrant.evidence_attestation.HMACEvidenceRegistryVerifier`. The separate receipt HMAC-SHA256 authenticates the persisted decision receipt for parties sharing the receipt secret. HMAC is not asymmetric third-party PKI and does not provide Ed25519 public verification.

The repository-native `gate_v01.warrant_adapter.evaluate_and_log_warrant` invokes `burhan_warrant.engine.evaluate_warrant`, and `udt_v01.adapters.ebi_adapter.evaluate_and_log_ebi_transition` invokes `ebi_v01.engine.evaluate_transition`; GATE uses these same adapters. UDT replay calls the real `replay_trace` and explicitly registers `gate_v01.warrant_adapter.replay_warrant_event` alongside UDT's built-in EBI replayer. Neither frozen engine nor `udt_v01/replay.py` is modified.

SQLite uses WAL mode and append-only update/delete triggers. UDT's SHA-256 hash chain detects internal tampering and reordering. It cannot reliably detect removal of the final event(s) unless the stored trace is checked against an externally retained trusted UDT `Checkpoint` (head hash and event count, optionally signed). This service does not yet provision or independently retain such external checkpoints; therefore it does not claim tail-truncation protection.

## Local demo and tests

~~~sh
python examples/refund_policy_demo.py
python3 -m unittest discover -s burhan_policy_gate/tests -v
~~~

The demo uses synthetic local fixtures and no paid model/API calls. Tests use only the standard library.

## Optional KAE/TII cognitive gate

The HTTP server uses the base policy engine by default. The KAE/TII adapter is
host-wired, not enabled by the default CLI. A host may pass a
`trusted_binding_resolver` to `create_server`; it must resolve the canonical
request digest to a host-controlled `TrustedBinding` containing a KAE kernel,
claim ID and scope. Never derive trusted bindings or authentication flags from
untrusted request JSON. With a resolver installed, missing, mismatched,
unverified or conflicting bindings block the decision. KAE support cannot
override a block from the base engine. TII records the decision; it does not
independently establish truth. The signed receipt includes the KAE state and
TII journal when cognitive mode is enabled. The default CLI and demo do not
claim to exercise this optional mode.

The integration tests in `tests/test_cognitive_engine.py` and
`tests/test_cognitive_http.py` exercise host-wired mode with synthetic trusted
fixtures. Production deployment requires a separately reviewed source of trusted
bindings and evidence; the adapter alone does not provision one.


## External receipt audit checkpoint

The receipt store can produce a deterministic ledger snapshot with
`ReceiptStore.audit_snapshot()`. Hosts may publish and verify it through the
`CheckpointAnchor` contract in `policy_gate.checkpoint`:

```python
from policy_gate.checkpoint import publish_checkpoint, verify_checkpoint

# anchor must be implemented by the host using independently controlled storage
publish_checkpoint(receipt_store, external_anchor)
result = verify_checkpoint(receipt_store, external_anchor)
```

No production remote anchor is bundled. The included checkpoint test double is
not suitable for deployment. See
[`EXTERNAL_AUDIT_CHECKPOINT.md`](EXTERNAL_AUDIT_CHECKPOINT.md) for trust-boundary,
rollback, stale-checkpoint, and operational requirements. A stale checkpoint
must not be reported as a verified current ledger.


## HTTPS external checkpoint client

A stdlib HTTPS client adapter is available in policy_gate.https_anchor. It requires an independently operated server implementing the atomic CAS contract. See HTTPS_CHECKPOINT_ANCHOR.md. The adapter alone does not provide remote storage or establish an independent trust boundary.


## Independent checkpoint service (reference)

The server-side reference implementation for the HTTPS anchor is available in
`policy_gate.checkpoint_service`. It uses SQLite WAL, per-tenant bearer tokens,
transactional compare-and-set, and append-only checkpoint history. It binds to
loopback and must sit behind a separately configured TLS reverse proxy. This is
not a hosted independent trust boundary; see
[`INDEPENDENT_CHECKPOINT_SERVICE.md`](INDEPENDENT_CHECKPOINT_SERVICE.md) for
setup, tests, and production deployment gates.
