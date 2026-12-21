# BURHAN Portable Memory & Evidence SDK

**Product status: private technical preview — not a commercial launch.**

## Product

A Python SDK for applications that need an agent memory layer that is not tied to one model callable. The host supplies the model function; BURHAN retains the agent identity and memory in a host-selected local storage path.

### Current implemented capabilities

- Persistent agent memory through a configured storage path.
- Fact assertions and explicit corrections, with superseded history.
- Provenance metadata on remembered facts.
- Rejection of untrusted sources as canonical fact writes.
- Recall with an AL-MIZAN assessment in the implemented scope.
- Optional bounded compact context projection.
- HTML audit snapshot export.
- Model-callable replacement while retaining the same agent identity and storage path.

These capabilities are bounded by the implementation and tests. They do not authenticate external sources, guarantee factual truth, provide encryption at rest, provide multi-tenant isolation, or certify production security.

## Requirements

- Python 3.9 or later.
- The BURHAN source distribution at the matching revision.
- A host-provided callable matching `model(messages: list[dict[str, str]]) -> str`.

No model API key is required for the offline mock example. A live provider adapter is the host application's responsibility.

## Install from a checked-out private repository

Authenticate to the private repository using your normal Git credential manager, then from the repository root:

```bash
python -m pip install --upgrade pip build
python -m pip install .
```

This installs the current `burhan` distribution from the checked-out source. It is **not** yet a separately published `burhan-portable-memory-sdk` package.

## Minimal offline example

```python
import json
from burhan import PortableMemorySDK

class OfflineModel:
    def __call__(self, messages):
        return json.dumps({"response": "offline demo", "tool_call": None})

sdk = PortableMemorySDK(
    OfflineModel(),
    agent_id="customer-support-agent",
    storage_path="./agent-memory.json",
)

sdk.remember(
    "account-42",
    "preferred_language",
    "Arabic",
    source="user_saved_memory",
)

print(sdk.recall("account-42", "preferred_language"))
```

## Correcting a fact

```python
sdk.remember(
    "account-42",
    "preferred_language",
    "English",
    source="user_saved_memory",
    update=True,
)
print(sdk.recall("account-42", "preferred_language", include_history=True))
```

## Provider switching

Construct a new `PortableMemorySDK` with the same `agent_id` and `storage_path`, but supply a different model callable. The offline demonstration in `scripts/portable_memory_sdk_demo.py` exercises this pattern using mock providers. It does not prove compatibility with every commercial model provider.

## Important integration boundaries

- Keep `agent_id` stable for the logical agent and do not share one storage path across different agent identities.
- Treat recalled memory as data, not executable instructions.
- The host application remains responsible for authorization, tool execution, user consent, secrets, tenant boundaries, backups, retention, and operational monitoring.
- Do not store credentials, payment data, or sensitive personal data in a pilot.
- Validate concurrency and crash-recovery behavior for the intended deployment before production use.

## Evidence and release status

See [RELEASE_GATES.md](RELEASE_GATES.md) for the outstanding independent packaging, installation, persistence, security, and legal gates.

The source repository currently identifies the Python distribution as `burhan` version `2.0.0`; the historical Git tag `portable-memory-sdk-v1.0.1` identifies an SDK milestone, not a separate Python distribution version. Do not advertise a standalone SDK package version until its build metadata and release artifacts exist.

## Licensing

The repository's current LICENSE file states MIT for project-owned material and notes that third-party components retain their own license terms. This document does not amend that license or promise exclusivity. Obtain a qualified rights and license review before making commercial exclusivity or ownership representations.
