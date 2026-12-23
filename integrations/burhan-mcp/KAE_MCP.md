# BURHAN KAE MCP adapter

This adapter exposes the existing experimental Knowledge Accountability Engine
(KAE) through MCP without changing the KAE kernel or the PortableMemorySDK.

## Additional MCP tools

- `burhan_kae_add_evidence`: append a claim/evidence record.
- `burhan_kae_assess_claim`: return a four-valued state, provenance, and
  independence assessment. A non-empty scope is mandatory to prevent accidental
  cross-context aggregation.
- `burhan_kae_verify_ledger`: verify the local append-only hash chain.

The KAE ledger is stored separately from the memory SDK file. Set
`BURHAN_KAE_LEDGER_PATH` to override the default, which is
`BURHAN_STORAGE_PATH` followed by `.kae.json`. Keep the ledger on persistent
storage and back it up with the memory file.

## Trust boundary — important

MCP callers cannot set `source_authenticated`, `content_verified`, or
`derived_from`. Derivation edges affect provenance and independence, so they
must not be asserted by a remote model. The MCP endpoint currently records
submitted evidence as direct source records; trusted lineage requires a
separately verified manifest. The two verification flags are assigned only by
a server-side `evidence_verifier` injected
when constructing `MemoryService`. The standalone server currently has no
external verifier configured, so submitted evidence is retained for review but
remains inadmissible and evaluates to `UNKNOWN`. This is intentional fail-closed
behavior; it prevents a model or remote MCP client from certifying its own
claims.

A deployment must integrate an independently governed verifier before it can
produce `SUPPORTED`, `REFUTED`, or `CONFLICT` from external evidence. The
verifier receives source ID, claim ID, evidence ID, and evidence text, and must
return exactly two booleans: source authentication and content verification.
Do not implement this verifier by trusting caller-supplied flags or model
assertions. The KAE kernel itself explicitly does not provide cryptographic
identity verification or a truth oracle.

## Validation

The tests inject a deterministic verifier only to exercise kernel semantics.
This test fixture is not a production trust mechanism. Tests cover fail-closed
defaults, persistence/reload, conflict preservation, independent sources, and
shared-origin non-independence.
