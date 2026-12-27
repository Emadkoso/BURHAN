# Unified Cognitive Kernel Integration (Research)

## Status

This is an opt-in orchestration facade on the `feat/unified-cognitive-kernel`
branch. It does not replace the existing engines and is not enabled implicitly
by the default BURHAN runtime.

The current composed path is:

`Observation → TII + CognitiveCycle/KAE → AL-MIZAN → Truth Verification → Warrant + EBI → UDT/GATE → optional host action → feedback/memory`

## Trust boundaries

- The host supplies `source_authenticated` and `content_verified` attestations.
  These flags must not be derived from model-generated text.
- `EvidenceItem.verified` is a separate AL-MIZAN host assertion.
- The semantic checker evaluates only whether a supplied quote supports the
  exact claim. It does not authenticate the source or establish objective truth.
- Without a semantic checker, Truth Verification returns
  `capability_limited` and the facade blocks.
- Warrant, EBI, and GATE are evaluated using their existing implementations.
- UDT records the declared observation, inference, component verdicts, and
  decision events. It does not expose or claim to record hidden model reasoning.
- A valid UDT hash chain proves integrity of the recorded trace, not truth of
  the payloads or correctness of the decision.

## Execution semantics

The default GATE policy is `enforce` with `block_on_undetermined=True`.
The host action is invoked only when the upstream evidence checks and GATE
return permission. The facade does not execute any action unless the caller
explicitly supplies an `action` callback.

If an action callback raises, the exception is propagated and the TII decision
is marked with an execution-failure outcome. A remote side effect may still
require host-side reconciliation if the callback failed after the remote
system accepted the operation.

## Offline integration tests

Run:

```bash
python -m pytest -q tests/integration/test_unified_cognitive_kernel.py
```

The tests cover:
- a permitted end-to-end path;
- fail-closed KAE/source-attestation behavior;
- missing semantic verification;
- EBI prohibition blocking an action;
- Warrant scope mismatch blocking an action.

These tests use deterministic local fixtures and do not call paid model APIs.

## Current boundary

This integration does not yet compose every BURHAN subsystem. Agent Brain,
multilingual semantic understanding, entity identity, temporal knowledge
revision, embodied adapters, MCP/tool registry, and cross-runtime execution
still need explicit adapters and dedicated integration tests before claiming
a complete unified runtime.
