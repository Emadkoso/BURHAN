# BURHAN — Policy Gate & Evidence Infrastructure (v2.0.0)

BURHAN is an **evidence and decision gate for high-stakes AI workflows**. It helps a host application decide whether a proposed action is supported by supplied evidence and configured policy before the host considers execution. This first product surface is a local HTTP service with an interactive Web Demo, four versioned Policy Packs, and persisted decision receipts.

AI agents can produce plausible proposals while losing track of the evidence, uncertainty, conflicts, or authority behind them. BURHAN addresses that boundary: it evaluates **structured claims and evidence** through the repository's existing Warrant, EBI, and GATE engines; preserves distinct UNKNOWN and CONTESTED states; and records a replayable UDT trace with a separately signed receipt. Deterministic, fail-closed checks make the decision path inspectable and prevent missing or invalid required evidence from being silently treated as permission.

BURHAN is an integration and enforcement layer—not a replacement reasoning model, a truth oracle, a hosted AI service, or an autonomous executor. A host application remains responsible for its own authorization and external actions.

## Start here: download, run, and try it

### 1. Requirements and download

- Python 3.9+ for the local service and tests.
- Docker (optional) for the container path.
- No third-party Python packages and no external frontend dependencies; the Web Demo is plain HTML, CSS, and vanilla JavaScript.
- Run from the repository root.

```sh
git clone https://github.com/Emadkoso/BURHAN.git
cd BURHAN
```

### 2. Configure local trust keys

The service uses **two separate secrets**. Set them before starting the server; replace the examples with securely generated values. Do not commit real keys or place them in request JSON.

```sh
export PYTHONPATH="$PWD/burhan_policy_gate:$PWD"
export BURHAN_ATTESTATION_SECRET='replace-with-a-random-secret-of-at-least-32-bytes'
export BURHAN_EVIDENCE_ISSUER_KEYS_JSON='{"local-demo-issuer":"replace-with-a-separate-issuer-secret"}'
```

- `BURHAN_ATTESTATION_SECRET` signs stored decision receipts. It must be at least 32 UTF-8 bytes.
- `BURHAN_EVIDENCE_ISSUER_KEYS_JSON` is a JSON object mapping trusted evidence issuer IDs to their shared HMAC keys. Warrant uses these keys to verify evidence-registry records. Provision issuer keys out of band.
- The Web Demo's `POST /demo/run` signs synthetic example evidence on the server. It needs a configured evidence issuer key; the browser never receives that key.
- Do not enable ephemeral receipt secrets for durable or production receipts. An ephemeral key cannot verify receipts after the process restarts.

### 3. Run with Python

```sh
export BURHAN_POLICY_GATE_HOST=127.0.0.1
export BURHAN_POLICY_GATE_PORT=8080
python -m policy_gate.server
```

Open the Web Demo at **http://127.0.0.1:8080/**. The server defaults to host `127.0.0.1`, port `8080`, and database file `burhan-policy-gate.sqlite3`. Optional configuration: `BURHAN_POLICY_GATE_HOST`, `BURHAN_POLICY_GATE_PORT`, and `BURHAN_POLICY_GATE_DB`.

### 4. Or run with Docker

Build from the repository root; the Dockerfile sets `BURHAN_POLICY_GATE_HOST=0.0.0.0`, `PYTHONPATH`, and exposes container port 8080.

```sh
docker build -f burhan_policy_gate/Dockerfile -t burhan-policy-gate .
docker run --rm -p 8080:8080 \
  -e BURHAN_ATTESTATION_SECRET \
  -e BURHAN_EVIDENCE_ISSUER_KEYS_JSON \
  burhan-policy-gate
```

The two environment variables must already be exported in the shell or supplied securely by your container platform. Do not bake secrets into the image. Open **http://127.0.0.1:8080/**.

### 5. Try the live Web Demo

The UI loads the versioned registry from `GET /domains`. Select any pack and run the four synthetic scenarios:

- **allow** — valid synthetic signed evidence.
- **conflict** — upstream evidence conflict; the adapter blocks before GATE.
- **unknown** — upstream evidence is unknown; it remains distinct from conflict and blocks before GATE.
- **tampered** — corrupted evidence signature; GATE blocks it.

The demo signs synthetic evidence server-side and stores a receipt for each completed run. Use **Verify Receipt** to fetch the stored receipt and check its receipt HMAC. Demo scenarios are fixtures for exercising the integration; they do not validate real legal, medical, merchant, or research claims.

## Supported Policy Packs

The packs are declarative, versioned adapters over the same native Warrant, EBI, GATE, and UDT interfaces. Their keys are the exact `domain` values accepted by the API.

| Domain key | Policy Pack | Intended use | Boundary / disclaimer |
|---|---|---|---|
| `refunds` | Refunds & Disputes | Refund, return, and payment-dispute policy checks | Operational policy check only; not financial, legal, or consumer-rights advice |
| `legal_compliance` | Legal & Compliance | Contract-clause, delegated-authority, and policy-conflict consistency checks | Decision-support / contract policy check only. **NOT legal advice** |
| `medical_research` | Medical Research Evidence | Research-claim evidence and source-attestation consistency checks | Research evidence consistency check only. **NOT clinical diagnosis or medical advice** |
| `custom` | Custom / Enterprise | Generic structured claim/evidence checks using caller-supplied native Warrant and EBI fields | Generic evidence and policy consistency check; results depend on supplied inputs and configured trust anchors |

The `custom` pack is a generic adapter, not a configurable policy authoring console or an enterprise certification.

## Integrate via HTTP API

Base URL for the default local configuration: `http://127.0.0.1:8080`.

### `GET /health`

Returns service version, default policy version, SQLite WAL storage status, and whether the receipt key is ephemeral. A degraded store returns HTTP 503.

```sh
curl -i http://127.0.0.1:8080/health
```

### `GET /domains`

Returns the four domain keys, policy versions, descriptions, disclaimers, scenario keys, and native ABI enum values.

```sh
curl -s http://127.0.0.1:8080/domains
```

### `POST /decide`

Submit a JSON object containing `request_id`, an optional `domain` (defaults to `refunds`), an optional `policy_version`, a structured `case`, a Warrant v1 `warrant_request`, and an EBI `ebi_transition`.

```sh
curl -s -X POST http://127.0.0.1:8080/decide \
  -H 'Content-Type: application/json' \
  --data-binary @request.json | tee response.json
```

`request.json` must contain complete native Warrant and EBI structures; empty placeholder arrays and objects are not a valid request. Warrant premises and evidence records must use the actual ABI fields. Each applicable signed evidence record must carry a `context_binding` matching the case's `request_type`, `transaction_id`, and `policy_id`. The signature must come from a configured trusted issuer, not from the requesting agent. Refund request types are `refund`, `return`, and `dispute`; non-refund packs require a non-empty domain-specific request type.

The response preserves separate product `decision` (`ALLOW` or `BLOCK`), native `gate_outcome`, Warrant and EBI states, reason codes, replay status, domain, policy version, receipt ID, and receipt signature. A disclosure or review outcome is not silently converted into permission to execute. When UNKNOWN or CONTESTED states short-circuit before GATE, `gate_invoked` is false and `gate_outcome` is null.

### `GET /receipt/{receipt_id}`

Fetch a stored receipt and its `integrity_valid` result. Unknown IDs return HTTP 404.

```sh
RECEIPT_ID=$(python3 -c 'import json; print(json.load(open("response.json"))["receipt_id"])')
curl -i "http://127.0.0.1:8080/receipt/$RECEIPT_ID"
```

### Demo endpoint

The UI calls `POST /demo/run` with `{"domain":"medical_research","scenario":"allow"}` (replace values as needed). Supported domains are `refunds`, `legal_compliance`, `medical_research`, and `custom`; supported scenarios are `allow`, `conflict`, `unknown`, and `tampered`. Synthetic evidence is signed server-side.

## Architecture

```text
Structured Claim + Evidence
          |
          v
Warrant  — request ABI, premise/evidence relation and scope
          |
          v
EBI      — epistemic state, uncertainty, conflict and authority
          |
          v
GATE     — enforcement policy and evidence-attestation checks
          |
          v
UDT      — event trace, replay and integrity checks
          |
          v
SQLite WAL receipt + HMAC-SHA256 receipt signature
```

For upstream Warrant UNKNOWN/CONTESTED or EBI unknown/contested claim states, the adapter records the evaluations and short-circuits before GATE. Otherwise, the original structured requests are passed to the real `EnforcementGate`. UDT replay uses the real `replay_trace`, UDT's EBI replayer, and the adapter's explicit Warrant replay registration.

## Repository map

| Path | What it contains |
|---|---|
| `burhan_policy_gate/` | **Start Here**: HTTP server, versioned policy packs, Web Demo, receipt storage, Dockerfile, and E2E tests |
| `burhan_warrant/` | Warrant ABI, evidence-registry attestation verifier, and frozen Warrant evaluator |
| `ebi_v01/` | Boundary Integrity Engine and epistemic / authority state model |
| `gate_v01/` | Enforcement policy, Warrant adapter, and `EnforcementGate` |
| `udt_v01/` | Event schema, hash chain, gap detection, and deterministic engine replay |
| `burhan/` | Broader cognitive kernel, memory, evidence, orchestration, and unified-kernel integration |
| `examples/` | Local examples, including `refund_policy_demo.py` |
| `integrations/`, `apps/` | Host, protocol, and application integrations |
| `tests/` | Repository-level regression and integration tests |
| `benchmarks/`, `research/`, `results/` | Experiments and retained evaluation artifacts; not product guarantees |
| `docs/` | Architecture, API, compatibility, rights, and engineering documentation |

For current open-PR triage, see [docs/TRIAGE_OPEN_PRS.md](docs/TRIAGE_OPEN_PRS.md). For the service-specific API, trust configuration, and replay notes, see [burhan_policy_gate/README.md](burhan_policy_gate/README.md).

## Honest limits and safety notice

### What the current implementation does

- Runs deterministic checks locally over **structured inputs** using the repository's real Warrant, EBI, GATE, and UDT components.
- Preserves UNKNOWN and CONTESTED as distinct states and exposes native engine outcomes separately from the adapter's ALLOW/BLOCK decision.
- Verifies evidence-registry records using the configured Warrant `HMACEvidenceRegistryVerifier`.
- Fails closed for required missing or invalid evidence attestation and for configured upstream unknown/conflict paths.
- Persists receipts in SQLite WAL and signs each receipt with HMAC-SHA256.
- Runs the browser demo without third-party frontend dependencies; the browser does not receive issuer or receipt secrets.

### What is not included or not proven

- **Structured-input boundary:** BURHAN does not independently establish that supplied facts are true, extract hidden model thoughts, inspect private chain-of-thought, or infer missing evidence. UDT records declared inputs, checks, verdicts, and replay data. A valid signature authenticates a statement from a configured key; it does not prove the statement is true or that the issuer is legally authoritative.
- **HMAC-SHA256, not Ed25519:** evidence-registry verification and receipt signing use shared-secret HMAC mechanisms. HMAC authenticates data among parties holding the shared key; it is not asymmetric third-party PKI and does not provide Ed25519 public-key verification or non-repudiation.
- **UDT tail truncation:** the SHA-256 hash chain can detect internal mutation and reordering, but cannot reliably detect removal of the final event(s) unless a trace is compared with an independently retained trusted UDT Checkpoint (head hash and event count, optionally signed). This service does not yet provision or independently retain that external checkpoint.
- **No external assurance claim:** this release does not claim regulatory certification, clinical validation, legal approval, independent third-party audit, or production security certification.
- **No external execution:** the service does not issue refunds, move money, file legal documents, make clinical decisions, or trigger payment operations. The host application remains responsible for authorization and any consequential action.
- **Operational hardening remains deployment-specific:** production use requires secure key provisioning and rotation, access control, durable backups, monitoring, policy review, and external checkpoint retention.

Legal and medical packs are narrow evidence-consistency / decision-support adapters. They are **not** legal advice, clinical diagnosis, or medical advice. Do not use their demo scenarios as proof of a real-world legal or clinical conclusion.

## Run tests

From the repository root:

```sh
make check-version
python3 -m unittest discover -s burhan_policy_gate/tests -v
python3 examples/refund_policy_demo.py
```

The Policy Gate tests are standard-library HTTP end-to-end tests. Passing tests do not replace deployment-specific threat modeling, review of actual policy rules, trusted-key provisioning, or external UDT checkpoint retention.
