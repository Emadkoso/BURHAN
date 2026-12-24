# Independent Security & Accountability Benchmark v1.1

## Scope

This benchmark evaluates four BURHAN-specific mechanisms against a separately
implemented SQLite reference:

1. Signed evidence integrity: valid Ed25519 signatures, evidence digest changes,
   signed metadata changes, invalid signatures, and source authorization.
2. Issuer independence: five distinct keys/source labels bound to one verified
   issuer entity versus five separately verified issuer entities.
3. Assumption invalidation: transitive derived-evidence dependencies are disabled
   when a root assumption is invalidated, while unrelated evidence remains active.
4. Disclosure policy: missing provider, provider failure, revoked grant, and
   expired grant must deny disclosure.

## Implementations compared

- BURHAN: \`local_evidence_verifier\`, \`KnowledgeAccountabilityKernel\`, and
  \`authorize_disclosure\`.
- SQLite reference: separately coded SQL-backed identity, dependency and policy
  checks, plus direct Ed25519 verification using the same cryptographic primitive.

The reference is intentionally not a production database product. Both sides
receive the same inputs and expected contract. The reference does not call
BURHAN's verification, KAE or policy functions.

## Run

\`\`\`bash
python -m pip install -e . pytest cryptography
python -m pytest -q tests/test_independent_security_benchmark_v1_1.py
python -m benchmarks.independent_v1_1.runner --json-out burhan-independent-security-v1.1.json
\`\`\`

No network, model, API key, or paid service is used.

## Interpretation

A pass establishes conformance to these finite adversarial cases only. It does
not prove real-world issuer independence: the host's verified issuer-entity
binding remains an explicit trust input. Nor does a valid signature prove that
the signed claim is true. This synthetic suite is not an external held-out
corpus or third-party audit.
