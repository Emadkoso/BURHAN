# Purpose-Bound Disclosure Invariant — research-only

**Status:** isolated research experiment; not production behavior.

## Motivation

Evidence authenticity, provenance, issuer trust, and topic scope do not by
themselves establish that a particular recipient may receive particular
personal-data fields for a particular purpose. This experiment specifies a
separate deterministic disclosure gate.

Conceptual prompts:
- An-Nur 24:27: permission before entering homes.
- Al-Hujurat 49:12: restraint around suspicion and spying.

These are ethical inspirations, not claims that the verses encode software
algorithms or a complete modern privacy framework.

## Contract

A disclosure is allowed only when the grant exists, is structurally valid,
not revoked, and not expired; purpose and recipient exactly match; and every
requested field is included in the authorized field set. Expiry is exclusive:
the grant is invalid at the exact expires_at timestamp.

Missing, malformed, ambiguous, expired, revoked, mismatched, or over-broad
requests fail closed with stable error codes. One unauthorized field rejects
the entire request.

## Run offline

From this directory:

    python -m unittest -v

Only the Python standard library is used. No network, database, API, secrets,
or external dependencies are required.

## Explicit limitations

- Reference contract and test harness only; no BURHAN runtime integration.
- Does not authenticate the grant issuer or validate a signature.
- Does not prove consent was informed, freely given, lawful, or obtained from
  the correct data subject.
- Cannot prevent recipient misuse after disclosure.
- Does not implement retention, deletion, backup, jurisdiction, or legal
  compliance rules.
- Assumes purpose and recipient identifiers are already normalized; fuzzy
  matching is intentionally excluded.
- Does not replace host authentication/authorization. Integration requires
  separate design review and explicit approval.

## Test coverage

18 deterministic tests cover allowed requests, narrower field subsets,
field-order independence, purpose mismatch, recipient mismatch, field
overreach, expiry boundary, revocation, absent/malformed authorization,
empty/duplicate fields, and invalid flags.

## Acceptance criterion

All tests pass and no malformed or unauthorized request returns ALLOW.
Passing validates only this isolated reference implementation. It does not
prove the existing BURHAN product already enforces this invariant or that
the harness has been integrated into production.
