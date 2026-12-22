# BURHAN SDK Demo Runbook

## Purpose

Demonstrate the current PortableMemorySDK behavior without a paid model API call or disclosure of internal architecture beyond the public SDK interface.

## Environment

- Authorized checkout of the private BURHAN repository at the reviewed revision.
- Python environment supported by the tested release artifact.
- Synthetic identifiers and values only.
- No API keys required for the offline fake-model demonstration.

## Install from the repository root

```bash
python -m pip install --upgrade pip build
python -m pip install .
```

This installs the current `burhan` distribution from the checked-out source. It is not a PyPI installation.

## Minimal demonstration

```python
import json
from burhan import PortableMemorySDK

class OfflineModel:
    def __call__(self, messages):
        return json.dumps({"response": "offline demo", "tool_call": None})

sdk = PortableMemorySDK(
    OfflineModel(),
    agent_id="demo-agent",
    storage_path="./demo-memory.json",
)

sdk.remember(
    "project-42",
    "current_status",
    "active",
    source="user_saved_memory",
)

print(sdk.recall("project-42", "current_status"))

sdk.remember(
    "project-42",
    "current_status",
    "maintenance",
    source="user_saved_memory",
    update=True,
)

print(sdk.recall(
    "project-42",
    "current_status",
    include_history=True,
))
```

## Demonstration sequence

1. Show the initial assertion and recall.
2. Create a new SDK instance with the same `agent_id` and `storage_path` to demonstrate persisted state.
3. Apply an explicit correction.
4. Show the active value and superseded history.
5. Call `ingest_untrusted(...)` and show that it returns `stored_as_fact: false`; do not describe this method as storing the raw text.
6. Generate and inspect `audit_snapshot_html()`.

## Claims allowed in the demo

- The SDK provides persistent memory through a configured storage path.
- The SDK supports explicit fact correction and history in the implemented scope.
- The SDK accepts a host-provided model callable.
- A model-callable replacement can reuse the same agent identity and storage path, subject to adapter compatibility.

## Claims not allowed without separate evidence

- Universal compatibility with Claude, GPT, Gemini, or every provider.
- Security certification, encryption at rest, multi-tenant isolation, or source authentication.
- Guaranteed factual truth.
- Production readiness for every deployment.
- A published PyPI package.
- Exclusive ownership or proprietary licensing.

Keep the complete output, Python version, wheel filename/hash (if testing a wheel), and source revision with any customer-facing test report.
