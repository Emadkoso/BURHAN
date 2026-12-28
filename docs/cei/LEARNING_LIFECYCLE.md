# CEI Evidence-Gated Learning Lifecycle v1

## Purpose

This phase connects experiment outcomes to durable knowledge revision. It does not
turn model output or a successful tool call directly into truth.

## Learning path

`PredictionRegistration -> PredictionObservation -> PredictionEvaluation -> LearningUpdate(PROPOSED) -> evaluate_learning_update -> LearningLedger`

The learning gate requires:

1. A `LearningUpdate` still in `PROPOSED` state and targeting the candidate unit.
2. A `VerificationReport` with `status=VERIFIED`, successful criteria, a verifier
   identifier, and evidence references.
3. Candidate provenance and supporting evidence.
4. Exact evidence-reference coverage across the update, candidate, and verification.
5. No attached contradicting evidence and no competing value for the same
   subject, predicate, and scope.

An accepted candidate is stored as `SUPPORTED`, never automatically as
`VERIFIED`. Execution verification establishes that a test met its registered
criteria; it does not establish that a proposition is universally true.

## Conflict behavior

If contradictory evidence exists, or an existing knowledge unit asserts a
different value in the same scope, the candidate remains `UNKNOWN` and the
decision is `CONFLICTED`. No majority vote, confidence averaging, or silent
overwrite is used. The ledger exposes a follow-up target asking for
discriminating evidence.

Insufficient provenance or evidence is not promoted. Failed or inconclusive
verification is blocked. Equivalent already-known scoped knowledge is marked
`DUPLICATE`.

## Persistence and integrity

`LearningLedger` stores every review decision in a JSON append-only event list.
Each event contains a monotonically increasing sequence, previous-event hash,
and SHA-256 event hash. Writes use a temporary file, fsync, and atomic replace.
Loading validates schema, event order, identifiers, and the complete hash chain.
The default in-memory mode is available for tests; pass a path to enable durable
storage. Accepted `SUPPORTED` units can be projected into the existing TII
knowledge-node store with `LearningLedger.project_to_tii(engine, save=True)`.
TII assigns a stable `cei-knowledge:<unit_id>` node ID, retains provenance and
supporting evidence as properties, and refuses to overwrite a conflicting node.
The TII snapshot then preserves the projection across reloads. The CEI ledger
remains the authoritative review journal; the TII node is its queryable
knowledge-graph projection.

The journal is append-only at the API boundary. It is not a tamper-proof remote
audit service: a local owner with filesystem access can replace the entire file
and recompute its hashes. Backups, external anchoring, and multi-process locking
are outside this phase.

## Next learning target

`LearningCycle.next_learning_targets()` returns unresolved decisions with a
deterministic next action. It does not generate a new hypothesis by itself.
A model adapter may later use these targets to propose a hypothesis and
experiment, but its output must pass the same evidence, approval, and review
gates.

## Explicit non-claims

This phase does not provide continuous autonomous learning, causal discovery,
external independent audit, automatic truth promotion, multi-agent consensus,
or unrestricted execution. It provides a durable evidence-gated update path, a non-overwriting projection
into TII's existing persistent knowledge graph, and deterministic follow-up
selection.
