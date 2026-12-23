# Shared Cognitive Evidence Kernel v1

## Status

Implemented as an additive Python integration layer on the current main baseline.
It gives Agent Brain, NPCBrain and the ground-robot embodied adapter the same
instance-isolated KAE evidence API. This is a shared evidence service, **not yet
a fully unified cognitive runtime**.

## Common API

Each runtime exposes `evidence_kernel` with the same operations:

- `record_evidence(...)`: append source-linked evidence. Authentication and
  content verification default to false; observations are UNKNOWN until an
  authorized verifier explicitly supplies both assessments.
- `add_justification(...)`: AND premises within one justification while
  retaining alternative justification paths.
- `state(claim_id)`: return UNKNOWN, SUPPORTED, REFUTED or CONFLICT.
- `provenance(...)`, `revoke_evidence(...)`, `revoke_source(...)`.
- `verify_ledger()`, `audit_summary()`, and `export_json()`.

Evidence, claim and source identifiers are namespaced by domain and runtime
instance. This prevents accidental evidence leakage between agents, NPCs or
robots. The caller remains responsible for authenticating sources and verifying
content; the ledger does not authenticate real-world identities or prove truth.

## Runtime mapping

| Runtime | Integration | Domain boundary retained |
|---|---|---|
| UniversalAgentBrain | Shared KAE service beside TII, fact lifecycle, entity identity and tool approvals | Model, credentials, tools and authorization remain host-owned |
| NPCBrain | Same KAE service beside TII, fact lifecycle and Al-Mizan governance | Native/game navigation and frame-budget behavior remain unchanged |
| UniversalEmbodiedAdapter | Same KAE service for robot-domain evidence | Adapter only records intent lifecycle; host controller validates and executes |

## Safety and compatibility

- Existing constructors remain source-compatible; the new service is created
  internally and does not change existing decision outputs.
- Unverified evidence is fail-closed and remains UNKNOWN.
- Conflicting support/refutation remains CONFLICT; no majority vote is used.
- The service is additive and does not alter the native C ABI or hardware control.
- Robot intent is still descriptive data. No ROS, PX4, actuator or hardware
  commands are issued by this integration.
- This v1 bridge does not yet make TII storage and KAE events one durable
  transaction. Callers must export and persist the KAE ledger separately.
- The ledger's source-authentication and content-verification booleans are
  external attestations, not checks performed by KAE itself.

## Acceptance

Run:

```bash
python -m pytest tests/test_shared_cognitive_kernel.py tests/test_universal_agent.py tests/test_embodied.py -q
```

Passing these tests establishes shared API conformance for the three Python
runtime entry points only. It does not establish physical robot safety,
cross-language parity, model reasoning uplift or full single-kernel unification.
