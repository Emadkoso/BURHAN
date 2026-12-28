# BURHAN — Policy Gate & Evidence Infrastructure (v2.0.0)

AI agents can propose refunds, returns, and dispute actions without reliably preserving the evidence and policy conditions behind those proposals. BURHAN Policy Gate is a local, deterministic HTTP boundary that evaluates structured claims through BURHAN's existing Warrant, EBI, and GATE modules, then stores a signed, replayable decision receipt before a host application considers execution.

It is an integration layer over existing modules—not a replacement reasoning engine, a hosted model, or an autonomous payment/refund executor.

## Start here: 5-minute quickstart

### 1. Requirements and trust configuration

Python 3.9+ is sufficient. The service uses only the Python standard library.

Configure a receipt-signing secret and a separate trusted evidence-issuer key. Use your own values; never put production secrets in source control, request JSON, or issue comments.

~~~sh
export PYTHONPATH="$PWD/burhan_policy_gate:$PWD"
export BURHAN_ATTESTATION_SECRET='replace-with-a-random-secret-of-at-least-32-bytes'
export BURHAN_EVIDENCE_ISSUER_KEYS_JSON='{"merchant-policy":"replace-with-a-separate-issuer-secret"}'
~~~

The first secret signs the service's decision receipts. The second is passed to the existing Warrant evidence-registry verifier.

### 2. Run the offline demo

~~~sh
python examples/refund_policy_demo.py
~~~

The demo uses synthetic local evidence and exercises three paths: ALLOW, upstream conflict/unknown BLOCK, and tampered evidence-attestation BLOCK. It makes no paid API calls.

### 3. Start the HTTP service

~~~sh
python -m policy_gate.server
~~~

The default address is `http://127.0.0.1:8080`; open the interactive manager demo at `http://localhost:8080/`. Verify health:

~~~sh
curl -s http://127.0.0.1:8080/health
~~~

### 4. Submit a policy decision

Create `request.json` with the API contract below: `request_id`, a Warrant v1 `warrant_request`, and an EBI `ebi_transition`. The Warrant request must contain its signed `evidence_registry`; its signature must be produced by a trusted issuer, not by the agent making the request.

~~~sh
curl -s -X POST http://127.0.0.1:8080/decide \
  -H 'Content-Type: application/json' \
  --data-binary @request.json | tee response.json
~~~

The response includes `decision`, native `gate_outcome`, distinct Warrant/EBI states, reason codes, replay status, receipt ID, and receipt HMAC signature.

### 5. Retrieve the persisted receipt

~~~sh
RECEIPT_ID=$(python -c 'import json; print(json.load(open("response.json"))["receipt_id"])')
curl -s "http://127.0.0.1:8080/receipt/$RECEIPT_ID"
~~~

A missing receipt returns HTTP 404. A retrieved receipt includes `integrity_valid`, which verifies its receipt HMAC.

### Docker

Build from the repository root:

~~~sh
docker build -f burhan_policy_gate/Dockerfile -t burhan-policy-gate .
docker run --rm -p 8080:8080 \
  -e BURHAN_ATTESTATION_SECRET \
  -e BURHAN_EVIDENCE_ISSUER_KEYS_JSON \
  burhan-policy-gate
~~~

Provide the environment variables securely through your deployment platform. Do not bake secrets into the image.

## API contract

### `GET /health`

Returns service version, default policy version, and SQLite WAL storage health. A degraded store returns HTTP 503.

### `POST /decide`

Request shape:

~~~json
{
  "request_id": "refund-123",
  "policy_version": "refund-policy.v1",
  "case": {
    "request_type": "refund",
    "transaction_id": "order-123",
    "policy_id": "merchant-returns-v1",
    "requested_amount_minor": 2500,
    "currency": "USD"
  },
  "warrant_request": {
    "schema_version": "warrant.v1",
    "request_id": "refund-123",
    "upstream_truth_status": "OK",
    "premises": [],
    "decision": {
      "target_relation": "descriptive",
      "target_scope": "policy_guidance",
      "error_cost": 0.2,
      "assumptions": []
    },
    "evidence_registry": [],
    "available_tests": []
  },
  "ebi_transition": {
    "transition_id": "refund-123-transition",
    "boundary_level": "claim",
    "input_claims": [],
    "output_claim": {}
  }
}
~~~

The empty arrays/objects above are placeholders, not a valid decision request. Supply actual Warrant ABI premises and evidence records and the EBI claim fields defined in `ebi_v01/spec.py`. Sign each applicable evidence record with a `context_binding` matching the case `request_type`, `transaction_id`, and `policy_id`; the service binds those fields into the Warrant verifier request. The service deliberately does not invent missing evidence or infer policy facts.

The HTTP/product `decision` is `ALLOW` or `BLOCK`. The native GATE outcome remains separately visible as `gate_outcome`: `ALLOW`, `REQUIRE_DISCLOSURE`, `ESCALATE_REVIEW`, or `BLOCK`. A disclosure/review outcome is not silently represented as permission to execute. When an upstream state is short-circuited before GATE, `gate_invoked` is false and `gate_outcome` is null; this avoids presenting an adapter-level block as a native GATE verdict.

### State preservation

- Warrant upstream truth is one of `OK`, `UNKNOWN`, or `CONTESTED`.
- EBI `epistemic_state` includes `unknown`; its `conflict_state` is independently `none` or `contested`.
- EBI decision verdict is `PERMITTED`, `RESTRICTED`, `PROHIBITED`, or `UNDETERMINED`.
- GATE outcomes retain their native vocabulary.

Warrant upstream UNKNOWN/CONTESTED and EBI unknown/contested claim states are recorded and short-circuited before GATE. The service preserves separate reason codes and response fields; UNKNOWN is not relabeled as conflict.

## Architecture

~~~text
Input Claim + Evidence
          |
          v
       Warrant  ---- validates warrant structure, evidence relation and scope
          |
          v
         EBI   ---- checks epistemic transition, uncertainty, conflict and authority
          |
          v
        GATE   ---- enforces evidence attestation and policy
          |
          v
  UDT Replayable Receipt
          |
          v
 SQLite WAL + receipt HMAC
~~~

For upstream UNKNOWN/CONTESTED or EBI unknown/contested states, the adapter records Warrant and EBI evaluations and short-circuits before GATE. Otherwise it passes the original structured requests to the real `EnforcementGate`. UDT replay uses the real `replay_trace`, UDT's EBI replayer, and explicitly registers `gate_v01.warrant_adapter.replay_warrant_event` at the adapter layer.

## Repository map

### Product front door

- `burhan_policy_gate/` — **Start Here** for the refund/return/dispute HTTP wedge, receipt storage, Docker image, and E2E tests.
- `examples/refund_policy_demo.py` — local no-paid-API demonstration of allow, upstream block, and tampered-attestation block.
- `docs/TRIAGE_OPEN_PRS.md` — read-only snapshot and dependency-aware triage of open PRs.

### Core evidence and decision layers

- `burhan_warrant/` — Warrant request ABI, evidence registry attestation, and frozen warrant evaluator.
- `ebi_v01/` — Boundary Integrity Engine and explicit epistemic/authority state model.
- `gate_v01/` — enforcement policy, Warrant adapter, and `EnforcementGate`.
- `udt_v01/` — event schema, hash chain, gap detection, and deterministic engine replay.
- `burhan/` — broader cognitive kernel, memory, evidence, orchestration, and unified-kernel integration.

### Integrations, tests, and research

- `integrations/` — host and protocol integrations, including MCP.
- `apps/` — application and workspace surfaces.
- `tests/` — repository-level regression and integration tests.
- `benchmarks/`, `research/`, `results/` — experiments, protocols, and retained evaluation artifacts; not product guarantees.
- `docs/` — architecture, API, compatibility, rights, and engineering documentation.

## Honest boundaries

### What this release provides

- Deterministic, local HTTP decisions over structured Warrant and EBI inputs.
- Evidence-registry signature verification through the existing `HMACEvidenceRegistryVerifier`, with trust keys supplied by the host.
- Fail-closed GATE handling when evidence attestation is missing, invalid, or the trusted verifier is not configured for verified premises.
- Distinct UNKNOWN and CONTESTED states and explicit native engine verdict fields.
- UDT hash-chain integrity, upstream-reference checks, and replay of both Warrant and EBI events.
- SQLite WAL receipt persistence and a separate HMAC-SHA256 signature for each receipt.

### What it does not yet guarantee

- It does not extract hidden model thoughts or private chain-of-thought. UDT records declared inputs, checks, verdicts, and replay data.
- It does not prove that a signed evidence statement is true or that its issuer is legally authoritative. A valid signature authenticates a statement from a configured key.
- HMAC-SHA256 proves integrity only among parties sharing a secret. It is not asymmetric third-party PKI and does not offer Ed25519 public-key verification.
- A SHA-256 hash chain detects internal mutation, deletion, and reordering, but cannot reliably detect tail truncation without comparing the trace to an externally retained trusted UDT Checkpoint (head hash and event count, optionally signed). This service does not yet provision or independently retain external checkpoints.
- SQLite WAL and append-only triggers are not a tamper-proof remote audit service. Production deployments need durable backups, access controls, secret rotation, and external checkpoint retention.
- This service does not execute refunds, returns, chargebacks, or payment operations. The host application remains responsible for authorization, user experience, and any external action.
- The refund-policy wedge is a technical integration surface, not legal advice or proof that any specific merchant policy is applicable.

## Run tests

~~~sh
python3 -m unittest discover -s burhan_policy_gate/tests -v
python3 examples/refund_policy_demo.py
~~~

The tests are standard-library HTTP end-to-end tests. They are not a substitute for deployment-specific threat modeling, trusted-key provisioning, external checkpoint retention, or review of the actual policy rules.
