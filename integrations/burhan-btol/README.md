# BTOL v1.0 — Turn-Gated Learning Observer

**Status: Proposed / Experimental Observer.** This package is not part of BURHAN core and does not modify or replace KAE, Ed25519 trust configuration, or Policy Provider decisions. It is an isolated integration prototype.

## Scope
- Observe turn-gated learning events and record Phi as telemetry only.
- Seal predictions with Ed25519 using the existing cryptography dependency.
- Evaluate numeric, categorical, and textual outcomes with predefined evaluators.
- Enforce exactly-once closure registration with SQLite UNIQUE(turn_id, n).
- Maintain a SHA-256 linked state chain with a monotonic sequence.
- Report trusted=False and timestamp_utc=None unless an external trusted timestamp provider is explicitly supplied.

Phi is non-interfering: it is excluded from committed learning state and cannot authorize, reject, or scale memory updates. This observer does not make truth or evidence-admissibility decisions.

## Threat model and limitations
SQLite atomic uniqueness protects against duplicate commits in the active database. A SQLite monotonic counter or hash chain alone does NOT resist backup/snapshot rollback, database replacement, or restoration of an older valid state without an independently protected external anchor. The local monotonic clock establishes ordering within its runtime; it is not a trusted wall-clock timestamp authority. Ed25519 authenticates signed bytes but does not prove prediction correctness or outcome truth.

## Validation status
Performance and calibration claims remain [ABSTAIN] until independently measured on predeclared, leakage-resistant evaluation data. No predictive improvement is claimed.

## Tests
Run from this directory:
```bash
python -m pytest -q tests
```
The tests cover temporal observer behavior, Phi non-interference, prediction sealing, typed outcomes, concurrent exactly-once SQLite closure, hash chaining, and clock trust signaling.
