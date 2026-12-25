# Warrant Shadow Runtime Hook v1

## Purpose

`WarrantShadowRuntime` is an opt-in facade that places the existing Warrant
Shadow Adapter immediately before the wrapped kernel's `begin_decision()`.
It observes the claim assessment and then forwards the original decision call.

This is an integration seam, not an automatic patch to `BurhanKernel`. A host
must deliberately wrap its kernel and supply a warrant context for each
decision it wants observed.

## Minimal use

```python
from burhan_warrant import WarrantShadowRuntime

# Use the host's existing kernel object. It must expose begin_decision()
# and, when no assessment_snapshot is supplied, assess_claim().
kernel = existing_kernel
runtime = WarrantShadowRuntime(kernel)

decision_id = runtime.begin_decision(
    {"task": "evaluate"},
    source_id="host",
    warrant_context={
        "claim_id": "claim-123",
        # Supply a host-owned evidence snapshot. Do not read private kernel
        # fields or infer evidence semantics from free text.
        "evidence_records": evidence_records,
        "warrant_annotations": {
            # Every premise needs explicit relation, scope and link status.
            "evidence-1": {
                "supports_relation": "predictive",
                "scope": "cohort-A",
                "link_status": "explicit",
            }
        },
        "target_decision": {
            "target_relation": "predictive",
            "target_scope": "cohort-A",
        },
    },
)
```

The wrapper delegates the rest of the kernel API through to the original
kernel. Existing calls without `warrant_context` are forwarded without
running the monitor.

## Assessment snapshot consistency

If the host has already called `assess_claim(claim_id)` in the same decision
cycle, pass that exact returned mapping as `assessment_snapshot` in
`warrant_context`. The adapter will use it and will not call
`assess_claim()` a second time. If omitted, the observer reads the claim once
immediately before `begin_decision()`.

Do not reuse an assessment snapshot after evidence has changed or across
decision cycles.

## Safety and data boundaries

- The observer runs before the wrapped `begin_decision()`.
- It does not call `record_evidence()`, `complete_decision()`, or any other
  kernel mutation method.
- The only observer-side write is to the separate `ShadowAuditLog`; it does
  not write to the kernel ledger or alter the decision payload.
- Monitoring exceptions are isolated. The wrapped `begin_decision()` is still
  called exactly once; the exception type is exposed as
  `runtime.last_shadow_error`.
- Warrant results are advisory audit records only. They do not block, approve,
  authorize, or execute decisions.
- `world_verified_promotion` remains false. Upstream `UNKNOWN` and
  `CONTESTED` states remain non-OK and cannot become unconditional
  `JUSTIFIED`.
- The kernel does not expose a public evidence-record read API. Therefore the
  host must supply the evidence snapshot and explicit warrant sidecar metadata.
  Missing or ambiguous relation/scope/link metadata fails closed.
- `ShadowAuditLog` is in-memory unless the host explicitly exports it with
  `export_jsonl(path)`. This hook does not silently persist audit data.

## Packaging

The standalone `burhan_warrant` package is included in the Python wheel and
source release archive so the runtime hook is importable from installed
distributions, not only from a repository checkout.

## Scope

This integration proves that a host using `WarrantShadowRuntime` invokes the
read-only observer immediately before decision creation. It does not claim
that every existing BURHAN caller has been migrated to the wrapper, nor that
all production decision paths are automatically monitored.
