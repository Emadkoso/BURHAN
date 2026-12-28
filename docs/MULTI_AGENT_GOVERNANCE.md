# Multi-Agent Governance Kernel

## Status and scope

This is the first deterministic control-plane increment for coordinating up to
100 agent identities. The default roster contains ten role-specialized agent
slots; `scale_roster(100)` expands it to ten slots per role.

**Agent slots are not running language models.** This module does not spawn
workers, call model providers, execute tools, edit files, open pull requests,
or merge code. A host application must provide worker processes and model
adapters. The module governs task assignment, evidence-bearing result
submission, independent review, host approval, and an in-memory audit chain.

It is intentionally additive and does not modify Warrant, EBI, GATE, UDT,
KAE, the existing Universal Agent Brain, or the Live Demo.

## Ten role families

| Role | Core capabilities |
|---|---|
| Coordination | Task decomposition and scheduling |
| Core engineering | Architecture and implementation |
| Research and evaluation | Research and benchmark design |
| Adversarial testing | Threat modeling and adversarial testing |
| Evidence and provenance | Evidence review, provenance audit, and high-risk independent review |
| Integration and runtime | Integration and runtime validation |
| Documentation | Documentation and developer experience |
| Independent review | Independent review and code review |
| Security | Security review, threat modeling, and critical-risk independent review |
| Release and quality | Release validation and quality assurance |

The roster is deterministic. Increasing from 10 to 100 preserves existing
identities and adds nine further members to each role family.

## Work lifecycle

1. Create a task with explicit required capabilities and risk.
2. Assign it only to an eligible agent with available capacity.
3. The assigned agent submits a summary, at least one evidence reference,
   changed paths, and an explicit test status. These references and the test
   status are declarations, not independent verification.
4. Risk determines the required independent review domains: low/medium require
   an independent reviewer; high requires an independent reviewer plus an
   evidence/provenance auditor; critical additionally requires a security
   reviewer. Reviewers must be distinct, and self-review is rejected.
   Code-changing results cannot be accepted unless the declared test status is
   `passed`; the reviewer/host must still verify the underlying test evidence.
5. Overlapping changed paths among active submitted tasks create a conflict.
   A configured host authorization callback must resolve the conflict; no
   majority vote or agent self-approval is used. The non-selected task can be
   requeued only through a separate host-authorized operation.
6. Only a host-authorized operation can authorize merge. Recording a merge
   outcome is separate from performing the merge itself.

## Minimal usage

```python
from burhan.multi_agent_governance import MultiAgentGovernance

governance = MultiAgentGovernance(
    agent_count=10,
    max_agents=100,
    host_authorizer=lambda actor, action: actor == "authenticated-owner",
)

# Grow the registry to 100 identities (this does not launch 100 models).
governance.scale_roster(100)

governance.create_task(
    "policy-audit-001",
    "Audit a policy-pack change",
    required_capabilities=["evidence_review"],
    risk="high",
)
assignment = governance.assign_task("policy-audit-001")

# The host worker executes the task and supplies the result and evidence.
governance.submit_result(
    "policy-audit-001",
    assignment["assigned_agent"],
    "Reviewed the policy-pack change.",
    evidence_refs=["commit:abc123", "test-run:run-456"],
    changed_paths=["burhan_policy_gate/packs/example.py"],
    test_status="passed",
)

# A different registered reviewer must review it.
governance.review_result(
    "policy-audit-001",
    "independent_reviewer-001",
    "accept",
    ["diff inspected", "relevant tests passed"],
)

# The callback must authenticate/authorize this host actor in the host system.
governance.authorize_merge("policy-audit-001", "authenticated-owner", True)

# Record only the host-reported result; this method does not merge code.
governance.record_merge("policy-audit-001", "authenticated-owner", True)
```

## Security and evidence boundaries

- Agent IDs and capabilities are assigned by the host-side roster. The host
  must authenticate worker and reviewer identities before calling this API;
  this module does not authenticate a worker or prove which model produced a result.
- The `host_authorizer(actor, action)` callback must consult the host's real
  authenticated identity and authorization policy. A caller-provided string
  alone is not authentication.
- Evidence references are required but are opaque identifiers. Their contents,
  authenticity, trust, and semantic truth are not verified by this control plane.
  Integrate actual BURHAN evidence engines where the host has the required
  structured inputs and trust configuration.
- The audit is an in-memory SHA-256 hash chain. It is not persistent, has no
  independently retained checkpoint, and does not prove the truth of recorded
  claims. Its verifier checks event links and the stored head hash; this still
  does not protect against a fully compromised host process. Report it as `in_memory_hash_chain`, not durable UDT verification.
- The initial implementation is synchronous and process-local. The host must
  serialize mutations; the class is not thread-safe. It is not a distributed
  scheduler, transaction coordinator, or exactly-once executor.
- `accepted` means independent workflow review accepted the submitted
  artifact under this module's checks. It does not mean a real-world claim is
  true, production-ready, or safe for consequential use.
- `merge_authorized` is a host approval record, not an actual GitHub merge.
  The host must perform the merge and then report its actual outcome.

## Current validation boundary

The accompanying tests specify roster scaling, capability routing, evidence
reference requirements, self-review rejection, failed-test rejection,
host-controlled merge approval, fail-closed test-status gating, defensive state
views, changed-path conflict detection, host conflict resolution and requeue,
and hash-chain consistency including head-hash mismatch detection. Risk-tiered
review requirements are exercised for high- and critical-risk changes.

A passing unit test establishes only the behavior exercised by that test.
Live model-worker orchestration, distributed concurrency, persistent audit
storage, independent checkpoints, and end-to-end GitHub operations remain
outside this first increment.
