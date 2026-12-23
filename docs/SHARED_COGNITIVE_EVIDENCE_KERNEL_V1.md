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

The cycle journal is itself a bounded SHA-256 hash chain with a retained
anchor sequence/hash when old events are compacted. Appends perform constant-time
tail/anchor checks with a full-chain audit every 128 events; restore and explicit
audit perform a full-chain verification. This detects local mutation but is not
a signed external checkpoint.

KAE's append-only event-chain JSON is stored per domain/instance in
`working_memory["cognitive_evidence_kernel_v1"][<domain>:<instance>]`. The cycle event journal and
supported-memory projection are stored in
`working_memory["cognitive_cycle_v1"]`. Both therefore travel with a TII
snapshot/save and are restored by the coordinator after a TII reload.
Agent Brain's existing `_persist()` saves them with its regular snapshot.
NPCBrain automatically journals each sanitized world observation and selected
command, then records the previous command's outcome from the next host
observation. These are explicitly unverified journal events, not authenticated
world facts; the existing deterministic NPC safety/planning logic remains in
control. NPCBrain preserves its namespaced cycle key and KAE ledger across episode resets. The embodied
adapter accepts an optional host-supplied TII instance and stable instance ID,
so the host can persist/reload the robot's KAE and cycle state through TII
snapshots. The adapter still does not restore live actuator/decision state.

## Runtime integration

- Agent Brain automatically journals each run as an observation digest,
  advisory decision and completion/failure feedback. Model output is never
  automatically promoted to verified evidence.
- NPCBrain exposes the same coordinator attached to its TII engine and retains
  evidence/memory state across episode resets. Hosts can invoke the common cycle
  around NPC world observations and actions without adding work to the hot tick
  path by default.
- UniversalEmbodiedAdapter automatically journals Observe, Decide and Feedback
  lifecycle events. Raw sensor observations enter the digest-only cycle journal,
  not KAE as authenticated evidence; the host adds a KAE evidence record only
  after it can provide a valid verification/authentication assessment. This
  avoids promoting every sensor sample or serializing the full KAE ledger on
  every sample. The robot adapter never actuates hardware.
- The existing game planner, model/tool approval layer, robot controller,
  safety interlocks and hardware execution remain host-owned.

## Epistemic and safety boundaries

- UNKNOWN is the default for unverified observations, including the automatic
  Agent/NPC/robot observation journals.
- Conflicts remain CONFLICT; no majority vote. A conflicting or later-revoked
  claim cannot be used to retrieve a previously projected TII memory item.
- Source authentication and content verification are explicit external
  attestations, not checks performed by the ledger.
- A decision assessment is not permission to execute a tool, NPC action,
  robot intent or physical movement.
- Only SUPPORTED claims may be projected into the coordinator's TII memory.
- The coordinator stores observation and proposal digests rather than raw
  payloads in its event journal. The supported-memory projection stores values
  supplied explicitly by the caller, rechecks their digest on retrieval, and
  refuses retrieval after their supporting claim is no longer SUPPORTED.

## Acceptance

```bash
python -m pytest tests/test_shared_cognitive_kernel.py tests/test_universal_agent.py tests/test_embodied.py -q
```

The tests cover shared cycle conformance, fail-closed epistemic behavior,
conflicts, revocation, tamper-evident journal chaining and rollover,
supported-memory revalidation, TII snapshot round-trip, automatic NPC
Observe/Decide/Feedback, NPC reset retention and robot TII snapshot reuse. Passing them does not establish
physical robot safety, cross-language parity, independent truth authentication
or model reasoning uplift.


## Matched cross-runtime evaluation

The offline benchmark `benchmarks/shared_cognitive_cycle_cross_runtime.py`
runs the same evidence task through Agent Brain, NPCBrain and
UniversalEmbodiedAdapter. It first exercises each runtime's native entry point,
then applies the same host-attested evidence lifecycle to the runtime's own
claim identifier:

1. Unverified observation must remain UNKNOWN and block advisory readiness.
2. Explicitly host-attested evidence must produce SUPPORTED and an advisory-ready
   assessment; execution authorization must remain false.
3. A supported value may enter the TII projection and must be readable.
4. An independently sourced authenticated contradiction must preserve CONFLICT
   and make the projected value unavailable on read.
5. Cycle-journal and KAE-ledger integrity checks must pass.

The report records per-runtime median/P95 latency and serialized TII snapshot
size before/after the run. CI runs 30 repetitions per runtime and uploads the
JSON report as an artifact. These are local deterministic software measurements,
not a claim about LLM reasoning accuracy, hardware safety, or production
throughput. The verifier is a deterministic test fixture; it is not an
independent third-party authentication service.
