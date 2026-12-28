# BURHAN Agent Runtime — Phase 2

## Scope

The runtime is a host-controlled execution adapter over the governed multi-agent
control plane. It can invoke explicitly injected role workers, bound concurrent
work, validate evidence-bearing worker results, and write a durable SQLite
hash-chain audit journal.

It does **not** instantiate language models, provide API credentials, grant
workers arbitrary tools, approve reviews, or merge repository changes. Governance
roster, task lifecycle, conflicts, and the governance event chain are persisted
as an atomic SQLite snapshot.

## Quick start

```python
from burhan.agent_runtime import AgentRuntime

def documentation_worker(task):
    # Replace with a trusted local model/provider adapter.
    # The adapter should return evidence references that can be independently checked.
    return {
        "summary": "Drafted the requested documentation",
        "evidence_refs": ["commit:abc123", "test:docs-suite"],
        "changed_paths": [],
        "test_status": "not_run",
    }

runtime = AgentRuntime(
    workers={"documentarian": documentation_worker},
    journal_path="./data/burhan-agent-runtime.sqlite3",
    max_workers=4,
)
runtime.create_task(
    "docs-001", "Document the API", ["documentation"], risk="low"
)
result = runtime.run_task("docs-001")
print(result["status"])  # review_required
print(runtime.audit()["integrity_valid"])
```

The worker is selected by the role of the agent assigned by the governance
kernel. A missing worker fails closed and is recorded. Worker output must
include a non-empty summary and evidence references; changed paths and test
status are passed to the governance policy.

## Concurrency

`run_many(task_ids)` uses a host-side `ThreadPoolExecutor` with a hard
`max_workers` bound. Governance mutations are serialized, while worker calls
can run concurrently. Results are returned in input order. Partial failures
raise `BatchExecutionError`, which exposes completed results and a per-task
failure map rather than silently dropping failures.

This is a synchronous adapter. Async model providers should be wrapped by a
host adapter or a future async runtime rather than blocking the event loop.

## Audit and persistence boundaries

The SQLite journal stores runtime events in an append-only table and chains
each event with SHA-256. It verifies event order, links, event hashes, and the
stored head hash on initialization and on audit.

The journal is durable, but it is **not tamper-proof**. A privileged actor who
can rewrite the complete database can recompute the chain. No independently
retained checkpoint or remote append-only witness is implemented yet.

Governance state is saved transactionally in a singleton SQLite snapshot after
each runtime-mediated mutation. On restart the runtime verifies the snapshot
digest, validates its schema, and verifies the embedded governance hash chain
before restoring tasks and roster. Host-authorization callbacks are never
serialized: the host must inject them again when constructing the runtime.
The digest detects accidental corruption, but it is not a signature and cannot
protect against a privileged actor who can rewrite the database and recompute
the digest. Distributed locking, multi-host scheduling, and independent external
checkpointing remain out of scope.

## Security model

- Workers are trusted host-injected callables; this module is not a sandbox.
- No GitHub client, merge function, credentials, or host-authorizer is passed to workers.
- A worker cannot approve its own output through this API.
- Reviews continue through the existing risk-tiered governance kernel.
- Merge authorization remains a separate host-controlled operation.
- Evidence references are recorded, not automatically proven true. A future
  evidence adapter must resolve and verify each reference against BURHAN engines.

## Validation

Focused tests cover durable journal reopen, governance restart recovery,
snapshot tampering, host-authorizer reinjection, missing workers, worker
exceptions, evidence-required outputs, risk-tiered review, bounded parallel
execution, and partial batch failures.
