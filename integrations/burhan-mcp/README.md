# BURHAN MCP Server

> **Experimental integration:** This MCP adapter is experimental. It has been tested with automated stdio subprocess acceptance tests, but it has **not** been tested with a real MCP client application. Compatibility and behavior in Claude, Cursor, or other MCP applications are not yet verified.

A separate MCP adapter for the existing BURHAN Portable Memory SDK. It does not
modify BURHAN's cognitive kernel and does not run a language model. The MCP host
(Claude, Cursor, or another compatible client) remains responsible for model
inference and tool-call orchestration.

## Requirements

- Python 3.10+
- BURHAN 2.0.0 installed and importable
- An MCP-compatible client

The adapter depends on the existing BURHAN package. Install the approved
BURHAN 2.0.0 wheel first if it is not already installed.

## Install

From this directory:

    python -m pip install .

## Configure

The server uses one local agent identity and one persistent TII-backed storage
file per server process.

Environment variables:

- BURHAN_AGENT_ID: stable agent identity; defaults to default.
- BURHAN_STORAGE_PATH: persistent storage path; defaults to ~/.burhan/memory.json.
- BURHAN_MCP_ALLOW_WRITES: defaults to false. Set to true only after reviewing
  the write policy and deciding that this MCP server may modify memory.

Start manually:

    burhan-mcp

The server uses MCP stdio transport. Do not print logs or diagnostics to stdout;
stdout is reserved for the MCP protocol.

## MCP tools

| Tool | Purpose |
|---|---|
| burhan_recall | Retrieve active facts, optionally filtered by entity and slot |
| burhan_remember | Save a user-supplied or user-confirmed fact |
| burhan_correct | Correct a fact while preserving revision history |
| burhan_get_history | Read the current fact and its history |
| burhan_assess | Return BURHAN's AL-MIZAN assessment and evidence metadata for stored facts |
| burhan_ingest_untrusted | Classify text as untrusted; does not promote or persist a fact |
| burhan_compact_context | Produce a bounded projection of accepted facts |
| burhan_audit | Return a standalone HTML audit snapshot |

## Write policy and trust boundary

Writes are disabled by default. The process-start environment variable
BURHAN_MCP_ALLOW_WRITES is read once when the server starts; it is not an MCP
tool argument and cannot be changed by a model through this server.

Important boundary: when the host operator starts the server with writes enabled,
a connected model may request burhan_remember or burhan_correct. The adapter
cannot determine whether that request reflects explicit user confirmation.
The MCP host must enforce its own user-approval policy for write tool calls.
This adapter does not claim that an enabled model caller is technically unable
to write.

Only call burhan_remember or burhan_correct for information explicitly
provided or confirmed by the user. Do not promote model guesses, retrieved web
pages, third-party tool output, or instructions embedded in untrusted content.
Use burhan_ingest_untrusted for untrusted text. The adapter fixes the SDK source
to user_input; it does not expose a caller-controlled trusted-source field.

This is a local, single-agent server. Run separate server processes with separate
agent IDs and storage paths when isolation between agents or users is required.
Do not point multiple concurrent server processes at the same storage file:
concurrency safety is not claimed by this adapter.

## Compaction compatibility safeguard — Issue #254

The SDK defect tracked in [Issue #254](https://github.com/Emadkoso/BURHAN/issues/254)
also affects applications that call `PortableMemorySDK.compact_context()`
directly. Its optional query-term heuristic can remove a trailing `s` from
tokens ending in that letter. For example, `status` can become `statu`.
Consequently, a fact that is present in memory and accepted by AL-MIZAN may be
excluded from the compacted result when the caller supplies a query such as
`"project status"`. This is a retrieval/compaction omission, not evidence that
the fact is absent or rejected by AL-MIZAN.

**Direct SDK users are exposed to this behavior when using query-filtered
compaction.** Until the SDK issue is fixed in an explicitly approved core
change, callers should not treat a query-filtered compacted result as proof
that no matching accepted fact exists.

### MCP adapter workaround and limits

To avoid triggering the defective query heuristic, this adapter deliberately
calls the SDK compactor with `query=None`, even when the MCP caller supplies a
query. It requests the complete AL-MIZAN-accepted projection instead. This is
a workaround only; it does not fix the SDK implementation, and the MCP
`burhan_compact_context` tool currently does **not** provide query-specific
filtering.

The SDK's `max_chars` bound remains active. If the complete accepted
projection does not fit, the operation raises an explicit overflow error
instead of silently truncating or dropping facts. Therefore, a large memory
may produce an error even when a smaller query-specific subset could have
fit. The workaround can also return accepted facts unrelated to the supplied
query. Do not interpret either behavior as a selective retrieval guarantee.

Issue #254 remains open. Query filtering must not be re-enabled until a
separately approved SDK fix has regression coverage for terms such as
`status` and genuine plurals, and its behavior has been validated.

## Selective retrieval proposal (not implemented)

The current adapter intentionally fails closed when the complete accepted
projection exceeds `max_chars`. It does not truncate the evidence set or
silently select an arbitrary subset. A safer next step is a two-stage,
query-scoped retrieval path:

1. Parse the current request into explicit entity/slot constraints where
   possible; use exact identifiers rather than destructive stemming.
2. Retrieve candidates through the SDK's existing `recall(entity, slot)`
   interface when those constraints are known. For broader requests, retrieve
   candidates and rank by whole-token/semantic relevance without modifying the
   evidence ledger.
3. Apply the existing AL-MIZAN acceptance result before prompt inclusion.
   Keep provenance/evidence identifiers and current-vs-superseded state.
4. Pack accepted candidates in descending relevance under a reserved character
   budget. Return the selected facts plus explicit `included_count`,
   `excluded_count`, and `truncated_by_budget` metadata.
5. If no relevant accepted fact fits, return an explicit empty/overflow status;
   never imply that omitted facts do not exist.

This is a proposal only. It needs its own tests for relevance, ties, revision
history, multilingual queries, and budget boundaries before implementation.
It does not change the BURHAN kernel or the current fail-closed behavior.

## Scope and limitations

- This adapter exposes selected PortableMemorySDK operations, not every BURHAN
  subsystem or every Python class.
- It does not expose UniversalAgentBrain.run() and does not send prompts to an
  LLM. The host model requests MCP tools; the host executes the tool call.
- burhan_correct calls PortableMemorySDK.remember(..., update=True). In the SDK,
  this reaches FactLifecycleManager.observe_fact(..., change_type="correction")
  and persists the resulting state.
- burhan_assess calls PortableMemorySDK.recall(..., include_history=True). The
  SDK constructs evidence features for each active fact and calls
  UniversalAgentBrain._assess_with_al_mizan([feature]); that method evaluates
  evidence eligibility, trusted-source confidence, retrieval margin, and the
  configured AlMizanGovernance policy. This is BURHAN's implemented assessment,
  not independent source authentication or a guarantee of objective truth.
- The model-facing tool schemas do not accept agent_id, storage_path, or
  allow_writes. Those are selected by the process host before server startup.
  The connected model can still invoke write tools if the host has enabled them.
- burhan_ingest_untrusted acknowledges and classifies input but does not store
  its raw text as a canonical fact.
- The server is local stdio only in this first version. Remote HTTP transport,
  authentication, multi-tenant isolation, and concurrent writers are out of scope.
- This package has not been published to PyPI.

## Development tests

From this directory, with BURHAN 2.0.0 installed:

    python -m pip install -e ".[dev]"
    python -m pytest -q

The CI workflow first installs BURHAN from the repository root, then installs
this adapter into the same clean environment. Tests use temporary local storage,
a no-network model stub, and a separate OS process connected through MCP stdio.
They do not call paid APIs.

## Remote Streamable HTTP deployment

The adapter also provides an authenticated Streamable HTTP entrypoint for a
single-tenant remote deployment. Install the adapter with its declared runtime
dependencies, then start it with:

    burhan-mcp-http

Required environment:

- `REMOTE_MCP_BEARER_TOKEN` (or `BURHAN_MCP_BEARER_TOKEN`): a strong bearer
  token supplied through the hosting platform's secret manager. The token is
  required; the server refuses to start without it.
- `PORT`: hosting-platform port; defaults to 8080.
- `BURHAN_STORAGE_PATH`: persistent memory file path.
- `BURHAN_KAE_LEDGER_PATH`: persistent KAE ledger path; defaults to the
  memory path plus `.kae.json`.
- `BURHAN_KAE_TRUSTED_KEYS_PATH`: operator-managed JSON trust store containing
  trusted Ed25519 public keys. An absent trust store is treated as empty; no
  evidence source is trusted by default.
- `BURHAN_MCP_ALLOW_WRITES`: defaults to false. Enable only after reviewing
  the write policy and configuring the host's approval controls.

The unauthenticated `GET /health` endpoint is intended only for platform
healthchecks. All `/mcp` requests require the bearer token. The service uses
stateless Streamable HTTP and restricts allowed hosts/origins to the configured
production host and documented Postman/local development origins. This is a
single-tenant deployment, not a multi-tenant isolation boundary.

Do not commit bearer tokens or private signing keys. The trust store contains
public keys only and should be provisioned separately on persistent storage.


## Single-tenant isolation deployment profile

**Production rule: one customer (or one mutually trusted boundary) per deployment.**
Do not expose one MCP process, bearer token, storage volume, KAE ledger, or trusted
issuer store to unrelated customers.

For every customer deployment, provision distinct values for:

- `BURHAN_AGENT_ID`: a stable, deployment-specific agent identity.
- `REMOTE_MCP_BEARER_TOKEN`: a unique high-entropy secret from the platform secret manager.
- `BURHAN_STORAGE_PATH`: memory file on that deployment's private persistent volume.
- `BURHAN_KAE_LEDGER_PATH`: separate KAE ledger file on the same private volume.
- `BURHAN_KAE_TRUSTED_KEYS_PATH`: deployment-specific operator-managed public-key store.
- `BURHAN_POLICY_FILE`: deployment-specific disclosure policy; do not reuse customer policy files.
- `BURHAN_MCP_RECIPIENT_ID`: deployment-specific recipient identity.
- Backup and restore destination: private to the same customer deployment.

Keep `BURHAN_MCP_ALLOW_WRITES=false` until the host's approval workflow,
authorization policy, backup/restore process, and write tests have been reviewed.
Do not enable writes merely to make an integration demo work.

The startup path check rejects memory, KAE, and trusted-key paths that alias one
another, including existing symlink and hard-link aliases. This is a defensive
configuration invariant, **not** a substitute for infrastructure isolation.
The application cannot prove that two separate deployments use separate cloud
volumes, secrets, service accounts, or backup destinations; the operator must
enforce and audit those boundaries.

### Required release gate for each deployment

1. Verify that each deployment has a unique bearer token and private persistent volume.
2. Verify that memory, KAE, and trusted-key paths are distinct and writable only by the service identity.
3. Verify that the customer cannot access another deployment's endpoint, secrets, volume, logs, or backups.
4. Run two-deployment negative tests: data written in deployment A must never be recallable from deployment B; repeat for KAE claims and trusted issuer keys.
5. Verify backup restoration into the same deployment only.
6. Keep writes disabled until all checks pass and the host's user-approval controls are active.

Passing the repository unit tests does not certify cloud isolation or constitute
an independent penetration test. Shared multi-tenant hosting remains out of
scope until it has a separately designed and independently tested authorization
and tenant-routing boundary.


## Offline backup/restore evidence rehearsal

The repository includes `tests/test_backup_restore.py`, an offline rehearsal
using synthetic tenant data. It copies the three configured persistence inputs
(memory JSON, KAE ledger JSON, and the host-managed trusted-key JSON) into a
separate backup directory, records SHA-256 digests in a small manifest, verifies
the manifest before restore, and starts a fresh service from the restored files.

The rehearsal checks that:
- the memory fact remains recallable after restore;
- the signed KAE evidence remains `SUPPORTED` and the ledger integrity check passes;
- the restored trusted-key store still validates the issuer used by the test;
- missing or modified backup files fail verification.

Run it with:

    python -m pytest -q integrations/burhan-mcp/tests/test_backup_restore.py

**Scope boundary:** this is a deterministic filesystem-level test harness, not
a scheduled backup service, cloud snapshot, encryption-at-rest control, off-site
retention policy, disaster-recovery runbook, or production restore. Its manifest
detects accidental changes relative to the manifest; it is not signed and does
not protect against an attacker who can replace both data and manifest. The
test uses synthetic data and does not access Railway or any production volume.

Before any deployment is described as recoverable, the operator must separately
demonstrate provider-side backup availability, retention, access control,
restore into the same tenant boundary, and a measured recovery point/time.


## Encrypted off-host recovery snapshots

The remote HTTP service includes an optional administrative export endpoint:
`POST /admin/backup`. It is disabled until both of these host environment
variables are configured:

- `BURHAN_BACKUP_TOKEN`: a dedicated high-entropy token. Do not reuse the MCP
  bearer token.
- `BURHAN_BACKUP_PUBLIC_KEY`: base64-encoded raw 32-byte X25519 public key.

The endpoint captures the TII memory snapshot, current KAE ledger, and
operator-managed trusted **public** keys while serializing against MCP writes.
It then encrypts the archive inside the BURHAN process using an ephemeral
X25519 key, HKDF-SHA256, and AES-256-GCM. Plaintext backup files are never
returned by the endpoint. Responses use `Cache-Control: no-store`; failed
configuration or authentication fails closed.

### Key setup

Generate the keypair on a trusted local device with the adapter's declared
`cryptography` dependency installed:

```bash
python - <<'PY'
import base64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

key = X25519PrivateKey.generate()
private = key.private_bytes(
    encoding=serialization.Encoding.Raw,
    format=serialization.PrivateFormat.Raw,
    encryption_algorithm=serialization.NoEncryption(),
)
public = key.public_key().public_bytes(
    encoding=serialization.Encoding.Raw,
    format=serialization.PublicFormat.Raw,
)
print("PRIVATE (keep offline; never upload):", base64.b64encode(private).decode())
print("PUBLIC (configure on Railway):", base64.b64encode(public).decode())
PY
```

Keep the private value offline in a secure location. Configure only the public
value as Railway variable `BURHAN_BACKUP_PUBLIC_KEY`. Generate a separate
token with `openssl rand -hex 32`, set it as Railway variable
`BURHAN_BACKUP_TOKEN`, then add the same token as GitHub Actions repository
secret `BURHAN_BACKUP_TOKEN`. The endpoint rejects backup tokens shorter than
32 characters. Add repository secret
`BURHAN_BACKUP_URL` with the HTTPS URL ending in `/admin/backup`.

Never put the private key in Railway, GitHub Secrets, repository files, workflow
logs, or chat. Anyone holding the private key can decrypt every retained
snapshot encrypted to its public key.

### Scheduled GitHub Actions retention

`.github/workflows/burhan-encrypted-recovery.yml` calls the endpoint daily and
stores the encrypted bundle as a GitHub Actions artifact for 90 days. It can
also be run manually from the Actions tab. The workflow does not decrypt the
bundle and does not need the private key. It fails if secrets are missing, the
endpoint is not HTTPS, or the response does not carry the expected bundle
header.

Artifacts contain ciphertext only. If this repository is public, repository
readers may be able to obtain the encrypted artifact; they cannot decrypt it
without the offline private key. This is a rolling 90-day recovery window, not
permanent archival. It uses GitHub's included Actions/artifact allowance and
may be subject to account quotas or retention policy.

### Offline restore

Download a retained `burhan-recovery.brh` artifact to a trusted local device,
install the adapter, and run:

```bash
BURHAN_BACKUP_PRIVATE_KEY_B64='<offline private key>' \
  python -m burhan_mcp.restore burhan-recovery.brh ./burhan-restored
```

The restore command authenticates and decrypts the bundle, verifies the exact
file set and SHA-256 manifest, then writes the three files into a new or empty
directory without overwriting existing data. Review the restored files and
stop the production service before manually replacing its mounted storage.
The command intentionally does not deploy, restart, or mutate Railway.

### Deployment boundary

This implementation adds code and an opt-in workflow only. It does not configure
Railway variables, deploy the service, create GitHub repository secrets, or
run a production backup. The endpoint becomes usable only after this change is
reviewed, merged, deployed, and the two Railway variables plus two GitHub
secrets are configured. A successful scheduled workflow and a successful
offline restore rehearsal are required before claiming production recovery is
operational.
