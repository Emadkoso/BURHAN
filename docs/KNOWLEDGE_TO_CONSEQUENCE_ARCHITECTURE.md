# Knowledge-to-Consequence Architecture

## Purpose

BURHAN now records a bounded, durable lifecycle for tool-mediated decisions. The goal is to preserve the chain between a model proposal, host authorization, execution, and the observed outcome. This is an architectural control plane, not a claim that a recorded decision is correct.

The design is motivated by broad epistemic and accountability questions raised by the Qur'anic themes of verification, knowledge limits, justice, responsibility, reflection, and consequences. The implementation is an engineering interpretation; the Qur'an is not a software specification, and these structures do not establish theological or objective truth.

## Core invariant

A model proposal is not authorization. Authorization is not execution. Execution success is not proof that the intended real-world outcome occurred.

Each transition is recorded separately and attributed to an actor.

## Decision record

TII decisions retain the existing goal, alternatives, constraints, evidence references, assumptions, risks, selected option, reasons, reversibility, and outcome. The record now also exposes:

- `lifecycle_status`: current state projection.
- `authorization_status`: host/approval authorization state.
- `affected_parties`: explicitly supplied party identifiers; empty means not assessed, not "nobody is affected".
- `predicted_outcomes`: explicitly supplied expectations; empty means no prediction was recorded.
- `revision_links`: links to decisions that this decision revises.

These fields must not be filled with invented values. In particular, a model-generated explanation is not independent evidence that a predicted outcome is likely.

## Append-only decision journal

TII snapshot schema v5 adds:

- `decision_events`: bounded ordered transition history.
- `decision_event_dropped`: count of journal events evicted by retention.
- `decision_status`: compact current-state projection retained while the decision itself remains retained.

The journal survives `reset_episode()`. Its transitions are validated:

```text
proposed
  -> awaiting_approval -> authorized -> executing -> succeeded | failed | outcome_unknown
  -> authorized -> executing -> succeeded | failed | outcome_unknown
  -> rejected | cancelled

awaiting_approval -> rejected | cancelled | expired
succeeded | failed | outcome_unknown -> evaluated
```

Legacy direct evaluation from `proposed` remains supported for compatibility. Terminal states cannot be silently reopened. A host may resolve `outcome_unknown` to succeeded or failed after reconciliation.

Schema v3 and v4 snapshots migrate with an empty decision journal. TII schema v6 additionally introduces the bounded canonical-identity and semantic-frame ledgers; v3-v5 snapshots migrate with those ledgers empty. Schema v5 requires the journal envelope. The event journal is bounded; after eviction, old transitions may be unavailable even though the current status projection remains. Decision records themselves are also subject to TII's bounded retention.

## Universal Agent integration

For model-proposed tool calls, Universal Agent now:

1. Creates a decision record and records `proposed`.
2. Lets the host tool registry and argument validator accept or reject the proposal.
3. Records `awaiting_approval` when human approval is required.
4. Records `authorized` only after the host allowlist or human approval authorizes it.
5. Persists `executing` before invoking a tool handler.
6. Records `succeeded` or `failed` from the handler's reported execution result.

A process crash while a decision is `executing` leaves an ambiguous state. The system must not blindly replay an arbitrary external side effect. The host must reconcile with the external system and then record the resolved outcome. This is not exactly-once execution.

Older pending-approval records without a decision identifier are migrated when approved by creating a linked decision record before execution.

## Canonical entity identity and persistent semantic frames

TII snapshot schema v6 adds a bounded semantic-frame ledger and a canonical identity registry. Each ingested frame is retained with its frame ID and turn ID. Each entity mention receives a deterministic mention ID derived from the frame ID and frame-local entity ID. Frame-local IDs are never treated as globally stable identities.

The identity registry separates three concepts:

- **Mention:** what a parser proposed in one specific frame, preserving its label and type.
- **Canonical entity:** a host-created durable identity with a stable entity ID and an explicit type.
- **Resolution:** an explicit host-approved link from one mention to one canonical entity.

Universal Agent records parsed frames and unresolved mentions across turns. The host can use the public Agent Brain APIs to register canonical entities, link mentions, merge duplicate identities, split mistaken links, and query exact-label candidates. Candidate lookup never links automatically. Embedding similarity, matching names, and parser output are not proof of identity.

Every write records a caller-supplied actor label, a TII-global logical sequence, and an audit event. The actor label is attribution metadata, not cryptographic authentication. Link and merge operations accept evidence-reference IDs; these IDs are preserved but are not independently authenticated by the registry. Entity and mention projections, semantic frames, and event histories are bounded by the TII memory limit; semantic-frame history also has a hard byte budget. Homonymous entities are allowed and exact-label lookup can return multiple candidates. Capacity exhaustion is explicit; the registry does not silently evict canonical identities that may be referenced elsewhere. Snapshot loading validates registry shape, bounds, and redirect cycles. Schema v3-v5 snapshots migrate with empty identity and semantic-frame ledgers.

Merges are explicit and redirects preserve old entity IDs. A mistaken mention link can be corrected by splitting that mention into a new canonical entity. This is an identity bookkeeping mechanism, not entity recognition: the parser must still identify mentions, and a trusted host must decide whether two mentions refer to the same real-world entity.

### Identity invariants

1. Similarity proposes candidates; it never establishes identity.
2. A frame-local mention is unresolved until a host explicitly links it.
3. Entity types must be compatible for links and merges.
4. Merges and splits are attributed and auditable.
5. A missing or truncated audit event does not erase the current identity projection.
6. No claim of universal identity resolution or NPC/native-runtime parity is made by this first integration.

## Retrieval and verified feedback

Generic lexical retrieval can confuse a transcript mentioning a domain with a structured lesson about that domain. Retrieval now recognizes exact query fields such as `domain=cooling` when the candidate contains the same typed property. This is a ranking signal only; it does not bypass evidence provenance, AL-MIZAN, or answerability checks.

The verified-feedback transfer probe now calls the production `UniversalAgentBrain.record_verified_feedback` API and its host-verifier callback instead of writing directly to TII. Its deterministic test double still tests persistence, retrieval, and benchmark plumbing—not autonomous learning, model reasoning uplift, or generalization by an LLM.

## Explicit limitations

- A host-supplied verifier is a trust boundary, not proof that the verifier is correct.
- Evidence references are identifiers; this journal does not independently authenticate their sources.
- Empty `affected_parties` or `predicted_outcomes` means the field was not assessed or supplied.
- `succeeded` means the handler reported success, not that the real-world goal was independently verified.
- `outcome_unknown` requires reconciliation; automatic retry is unsafe for arbitrary external side effects.
- Bounded retention means old event history can be truncated.
- Decision confidence is not a calibrated probability.
- This work does not establish superiority over other AI models.

## Validation

The regression suite covers schema migration, durable lifecycle transitions, reset persistence, tool approval/execution transitions, exact structured-property retrieval, and verified-feedback transfer after a process restart. GitHub Actions is the required remote validation gate; local tests must also be run in the repository's Codespaces environment before merge.
