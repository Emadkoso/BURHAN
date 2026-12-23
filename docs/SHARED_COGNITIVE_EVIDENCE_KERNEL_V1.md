# Shared Cognitive Evidence Kernel v1 — Unified Cycle

## Status

Agent Brain, NPCBrain and UniversalEmbodiedAdapter expose one common
`CognitiveCycleCoordinator` over the KAE evidence ledger and a TII memory
instance. The cycle is:

`observe -> evidence -> verify -> decision assessment -> feedback -> memory update`.

This is a shared protocol and persisted evidence/memory projection, not a single
monolithic decision engine. Domain-specific planners and execution authorities
remain separate.

## Common runtime API

Each runtime exposes:

- `cognitive_cycle.observe(...)`: hash an observation, append a KAE evidence
  reference, and record an audit event. Raw observation payloads are not copied
  into the cycle journal. Authentication and verification default to false.
- `cognitive_cycle.verify(claim_id)`: return the four-valued epistemic state,
  admissibility and provenance.
- `cognitive_cycle.decide(decision_id, claim_id, proposal)`: assess a proposed
  decision. By default only SUPPORTED claims are advisory-ready. The result
  always sets `execution_authorized=False`.
- `cognitive_cycle.feedback(...)`: append outcome metadata; feedback is not
  promoted to evidence unless a caller explicitly supplies verified source
  attestations and a claim.
- `cognitive_cycle.remember_supported(claim_id, key, value)`: update the
  TII memory projection only when the claim is SUPPORTED. UNKNOWN, REFUTED and
  CONFLICT values are withheld.
- `cognitive_cycle.audit()`: report cycle and KAE ledger integrity summaries.

## Persistence

KAE's append-only event-chain JSON is stored in TII
`working_memory["cognitive_evidence_kernel_v1"]`. The cycle event journal and
supported-memory projection are stored in
`working_memory["cognitive_cycle_v1"]`. Both therefore travel with a TII
snapshot/save and are restored by the coordinator after a TII reload.
Agent Brain's existing `_persist()` saves them with its regular snapshot.
NPCBrain preserves these keys across episode resets. The embodied adapter owns
an in-memory TII instance; the host must persist its TII snapshot if durable
robot memory is required.

## Runtime integration

- Agent Brain automatically journals each run as an observation digest,
  advisory decision and completion/failure feedback. Model output is never
  automatically promoted to verified evidence.
- NPCBrain exposes the same coordinator attached to its TII engine and retains
  evidence/memory state across episode resets. Hosts can invoke the common cycle
  around NPC world observations and actions without adding work to the hot tick
  path by default.
- UniversalEmbodiedAdapter automatically journals Observe, Decide and Feedback
  lifecycle events. Raw observation payloads are not retained by the journal,
  and the robot adapter never actuates hardware.
- The existing game planner, model/tool approval layer, robot controller,
  safety interlocks and hardware execution remain host-owned.

## Epistemic and safety boundaries

- UNKNOWN is the default for unverified observations.
- Conflicts remain CONFLICT; no majority vote.
- Source authentication and content verification are explicit external
  attestations, not checks performed by the ledger.
- A decision assessment is not permission to execute a tool, NPC action,
  robot intent or physical movement.
- Only SUPPORTED claims may be projected into the coordinator's TII memory.
- The coordinator stores observation and proposal digests rather than raw
  payloads in its event journal. The supported-memory projection stores values
  supplied explicitly by the caller.

## Acceptance

```bash
python -m pytest tests/test_shared_cognitive_kernel.py tests/test_universal_agent.py tests/test_embodied.py -q
```

The tests cover shared cycle conformance, fail-closed epistemic behavior,
conflicts, revocation, TII snapshot round-trip, NPC reset retention and the
robot Observe/Decide/Feedback audit path. Passing them does not establish
physical robot safety, cross-language parity, independent truth authentication
or model reasoning uplift.
