# CEI Phase 6 — Sandboxed Execution Adapter

## Scope

An additive, deterministic, in-process adapter for a fixed allowlist of pure
operations. It does not modify the existing BURHAN epistemic kernel, memory,
model adapters, or general tool runtime.

## Safety boundary

- Dry Run is the default and returns a preview without evaluating the operation.
- Non-dry-run calls require a Phase 5 permit bound to the exact request digest
  and checked against an explicitly supplied UTC execution timestamp.
- The only supported operations are `text.length`, `text.contains`,
  `number.add`, and `number.compare`.
- Parameters must be finite JSON objects with exact operation-specific fields.
- No arbitrary Python, shell, subprocess, filesystem, network, dynamic import,
  scheduler, plugin, or external API execution is available.
- Results are returned in memory as canonical JSON with a SHA-256 output
  reference. No files are written and no external side effects occur.

## Protocol integration

The adapter checks the Phase 5 `ExecutionRequest` fingerprint and
`ExecutionPermit` request reference and validity window. The caller remains
responsible for recording STARTED and terminal events in the Phase 5 ledger,
then obtaining independent verification of the actual output. The adapter's
result alone is not a VerificationReport and does not promote knowledge.

## Limitations

This is a constrained reference adapter, not an operating-system security
sandbox or a production authorization service. Permit identity is not
cryptographically authenticated here; trusted identity, revocation, trusted
time, durable audit, and tamper-evident storage remain host-layer concerns.
Dry Run is not approval. A permit is not a safety certification. The allowlist
contains only local computations and is not suitable for arbitrary real-world
actions.

## Acceptance

Run: `python -m unittest discover -s tests/cei -v`
