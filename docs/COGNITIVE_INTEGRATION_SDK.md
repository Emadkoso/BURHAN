# BURHAN Cognitive Integration SDK

## Purpose

`CognitiveIntegrationSDK` provides one small host-facing API over the existing
Agent Brain, NPCBrain, and UniversalEmbodiedAdapter cognitive-cycle contracts.
It is a facade, not a new cognition engine, memory database, authentication
service, truth oracle, or action executor.

## Quickstart

```python
from burhan import CognitiveIntegrationSDK, UniversalAgentBrain

agent = UniversalAgentBrain(model_callable, persistence_path="agent-memory.json")
sdk = CognitiveIntegrationSDK.attach(agent)

obs = sdk.observe(
    "request-001", {"request": "inspect status"}, source_id="application-input",
    claim_id="status-request-001",
)
assessment = sdk.assess(
    "decision-001", "status-request-001", {"intent": "summarize"},
)
print(obs["epistemic_state"])
print(assessment["execution_authorized"])  # always False
```

## Supported operations

| Method | Contract |
|---|---|
| `observe(id, payload, source_id=..., claim_id=...)` | Digest-only observation; defaults to UNKNOWN and does not authenticate the source |
| `record_host_attestation(...)` | Records host-supplied authentication/content-verification flags; does not verify those flags |
| `verify(claim_id)` | Returns UNKNOWN, SUPPORTED, REFUTED, or CONFLICT; support_provenance and refutation_provenance distinguish both sides, while provenance contains their deduplicated union |
| `assess(decision_id, claim_id, proposal)` | Records an advisory assessment; never authorizes execution |
| `feedback(decision_id, outcome)` | Records host-reported outcome metadata; not independent verification |
| `remember_supported(claim_id, key, value)` | Stores only while the claim is SUPPORTED |
| `get_memory(key)` | Revalidates claim state and value digest before returning |
| `audit()` | Reports shared cycle and evidence-ledger integrity |

## Runtime attachment

Attach the same facade to an existing runtime:

```python
from burhan import (
    CognitiveIntegrationSDK, NPCBrain, UniversalAgentBrain,
    UniversalEmbodiedAdapter,
)

agent_sdk = CognitiveIntegrationSDK.attach(UniversalAgentBrain(model_callable))
npc_sdk = CognitiveIntegrationSDK.attach(NPCBrain(ticks_per_game_day=86400))
robot_sdk = CognitiveIntegrationSDK.attach(UniversalEmbodiedAdapter("robot-sim"))
```

The facade delegates to each runtime's existing `CognitiveCycleCoordinator`
and evidence kernel. It does not create duplicate memory or evidence stores.

## Trust and execution boundary

- Observation payloads are hashed by the shared cycle; they are not treated as authenticated evidence.
- `record_host_attestation` stores explicit host assertions. The host must authenticate principals, verify sources/content, and protect its attestation path.
- Provenance, trust, and truth remain distinct. Contradictions remain CONFLICT; there is no majority-vote resolution.
- Only SUPPORTED claims may be projected into shared memory; reads revalidate support and payload integrity.
- Every assessment keeps `execution_authorized=False`. The host alone validates permissions and executes model tools, game actions, or robot commands.
- Feedback is a host report, not independent proof that an action occurred.
- Do not pass secrets or unnecessary personal data in observation payloads; the cycle retains digests and metadata.

## Conformance tests

```bash
python -m pytest -q tests/test_cognitive_integration_sdk.py tests/test_shared_cognitive_kernel.py
```

Passing these tests establishes software contract conformance for the tested
Python environments. It does not certify third-party source authenticity,
LLM accuracy, engine compatibility, physical robot safety, or production readiness.
