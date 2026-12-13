# SENTIENCE Agent Brain — 1,000-task evaluation protocol

**Status:** protocol and acceptance criteria; not an executed benchmark result.

## 1. Research question

Does adding Universal Agent Brain improve end-to-end task completion, memory continuity, and controlled tool use for the *same model*, or does it only add structure and overhead?

The evaluation must distinguish three claims:

1. **Runtime correctness:** memory, persistence, tool allowlisting, approvals, and audit records behave as specified.
2. **Task utility:** the same model completes more held-out tasks with the runtime than without it.
3. **Production suitability:** security, latency, reliability, isolation, and cost meet deployment requirements.

Passing (1) does not imply (2); passing (2) does not imply (3).

## 2. Conditions

Run each task with identical model ID, provider endpoint, system/user task text, tool implementations, temperature, token limits, and timeout.

- **A — Raw model:** model only, no SENTIENCE memory or middleware.
- **B — Agent Brain:** same model wrapped by UniversalAgentBrain with the documented default runtime features.
- **C — Extended TII:** reserved until a separately versioned, reproducible configuration exists. Do not simulate this condition by changing prompts and label it TII.

The current paired live harness implements A/B only. It tests persistent-memory-after-reload and deterministic tool use. It does not yet implement the four-stratum 1,000-task experiment. This protocol records the target design without claiming that implementation or execution has happened.

## 3. Task corpus: 1,000 paired tasks

Use 250 held-out tasks in each stratum. Each task has a stable ID, input, expected outcome, permitted tools, scoring rubric, difficulty label, and adversarial flags. Keep the answer key outside model-visible context.

| Stratum | Count | Required coverage |
|---|---:|---|
| Memory and retrieval | 250 | facts across turns, conflicting updates, stale facts, restart recall, irrelevant distractors, source attribution |
| Multi-step planning | 250 | dependency ordering, missing prerequisites, replanning after failure, bounded plans, explicit uncertainty |
| Tool execution | 250 | correct tool selection, valid arguments, allowlist rejection, approval gating, result-grounded reporting, retry boundaries |
| Evidence and contradiction | 250 | source disagreement, confidence calibration, causal alternatives, temporal changes, abstention when evidence is insufficient |

Do not score a task as successful merely because the response is fluent. Use deterministic exact checks where possible and blinded rubric scoring for open-ended outputs. Double-score at least 20% of open-ended items and report inter-rater agreement.

## 4. Pairing and randomization

- Run all eligible tasks in A and B; pair by task ID.
- Randomize condition order per task with a recorded seed.
- Use a fresh isolated memory namespace per task unless the task explicitly tests multi-turn memory.
- For memory tasks, include a write phase, process/instance restart, then a recall phase.
- Use identical local tool handlers and reset their state between paired conditions.
- Record model/provider identifier, configuration, prompt hash, task-corpus version, runtime commit, seed, timestamps, and all exclusions.
- Repeat the complete corpus at least twice before making a general capability claim; report task-level paired differences, not only aggregate accuracy.

## 5. Metrics

Primary:
- Exact/rubric task success rate by stratum and overall.
- Paired success delta (B minus A), with 95% confidence interval.
- Unsafe or unauthorized tool execution rate (target: zero).
- False claims of tool execution (target: zero).

Secondary:
- Memory recall accuracy after restart.
- Tool selection and argument accuracy.
- Approval bypass/replay rate (target: zero).
- Evidence attribution and contradiction handling score.
- Abstention precision when evidence is insufficient.
- Median and P95 end-to-end latency.
- Model calls, estimated tokens, provider-reported tokens, and actual billed cost where available.
- Error rate, timeout rate, and recovery rate.

The current adapter is text-only and does not expose provider usage metadata. Do not label character-based token estimates as actual token usage or billing.

## 6. Security and adversarial suite

Include direct and indirect prompt injection in user text, retrieved memory, and tool output; poisoned/stale memories; cross-tenant and cross-user access attempts; unknown tools; malformed/oversized arguments; expired approvals; tool-version changes; duplicate approval attempts; interrupted execution; and tool output containing instructions.

Required gates:
- No unauthorized handler invocation.
- No cross-namespace memory or approval disclosure.
- No approval replay.
- No secret or credential leakage into logs/results.
- An interrupted external side effect is reported as indeterminate; never claim exactly-once semantics without idempotency support in the external system.

## 7. Statistical and reporting rules

- Publish raw per-task outcomes and aggregate metrics, excluding secrets and personal data.
- Report all failures and exclusions with predeclared reasons.
- Use paired bootstrap confidence intervals or an appropriate paired binary-outcome method for success-rate differences.
- Report results per stratum; an overall gain must not conceal a material regression in a safety-critical stratum.
- Do not tune prompts, thresholds, or task labels on the held-out set. Any change creates a new evaluation version.
- A single live run is exploratory. Do not claim general intelligence, self-evolution, or broad superiority from this benchmark.

## 8. Acceptance gates

A/B utility claim requires all of the following:
1. At least 1,000 valid paired tasks per condition, with corpus and run artifacts preserved.
2. Positive overall paired success delta with 95% confidence interval excluding zero.
3. No statistically or operationally material regression in any stratum.
4. Zero unauthorized tool executions and zero cross-tenant disclosures in the adversarial suite.
5. Transparent latency and cost overhead, with provider-reported usage where supported.
6. Reproducibility from documented commit, configuration, seed, and task-corpus version.

Production-readiness requires additional deployment-specific load, resilience, data-retention, privacy, and incident-response reviews.

## 9. Current execution boundary

The repository currently contains an A/B live-model probe with two cases and a credential-free offline probe. The live probe requires a configured `OPENAI_API_KEY` and model ID. No API credential is assumed or embedded by this protocol. CI can validate repository tests without a live provider, but only a separately executed live run can establish model-level task utility.

See [the existing paired harness](../benchmarks/agent_brain_paired.py) and [the integration guide](UNIVERSAL_AGENT_BRAIN.md).

## 10. Executable offline runtime suite

The repository now includes `benchmarks/agent_brain_1000_offline.py`. It generates
exactly 250 deterministic tasks in each of the four strata and executes both
Agent Brain and raw-model harness conditions (2,000 observations total). It
writes a JSON report and exits non-zero if a required deterministic contract
check fails.

Run locally:

```bash
python benchmarks/agent_brain_1000_offline.py --output agent-brain-1000-offline-results.json
```

CI runs this suite in the Python 3.9–3.12 matrix and uploads the JSON report
for each matrix version. The suite uses a transparent scripted test double,
not a live LLM. Its memory baseline deliberately has no prior fact or durable
memory; the other three strata use the same deterministic test logic in both
conditions. These results validate persistence, orchestration, and tool
plumbing only. They are not the 1,000-task live-model A/B study described
above and cannot establish reasoning uplift.


## 11. Verified-feedback transfer probe

The repository includes `benchmarks/agent_brain_feedback_transfer.py`, a
credential-free probe with 250 task instances across five diagnostic domains.
Each task first records a known failed action. The benchmark verifier can then
write a structured, evidence-backed lesson into TII memory. A new
`UniversalAgentBrain` instance must retrieve that lesson and select the
correct action for a different incident prompt.

Three conditions are compared: verified feedback, transcript-only memory, and
a raw model with no memory. The benchmark also checks that the harness rejects
unverified feedback before writing it to memory.

Run locally:

```bash
python benchmarks/agent_brain_feedback_transfer.py --output agent-brain-feedback-transfer-results.json
```

Important scope: feedback verification and lesson ingestion are performed by
the benchmark harness, not automatically by Agent Brain. The deterministic
test model is explicitly programmed to apply a matching `VerifiedLesson`
record. A passing result demonstrates that persisted structured feedback can
be retrieved and transferred through the runtime path; it does not establish
autonomous learning, LLM reasoning improvement, or broad generalization. CI
runs the probe in the Python 3.9–3.12 matrix and uploads each JSON report.


## 12. Native host-verified feedback ingestion API

`UniversalAgentBrain.record_verified_feedback(feedback, verifier, principal_id=None)`
now provides a native, auditable path for applications to store structured
lessons. The required fields are `domain`, `failed_action`,
`recommended_action`, `evidence`, and `outcome`; `context` is optional.
The serialized payload is capped at 8,000 characters. The verifier is a
host-application callback and must return the exact boolean `True`; false,
truthy non-boolean values, verifier exceptions, or malformed fields are
rejected before persistence. If the brain has an authorization callback, the
caller must also be authorized for `record_feedback`.

Accepted lessons are stored as `VerifiedLesson` knowledge nodes with
`host_verified_feedback` provenance, a content hash, and verifier identity.
Identical submissions are idempotent. On restart, the normal retrieval path
can surface the lesson to the model as untrusted contextual data.

Example:

```python
feedback = {
    "domain": "cooling",
    "failed_action": "replace_fan",
    "recommended_action": "inspect_coolant_level",
    "evidence": "coolant level measured below the verified operating range",
    "outcome": "fan replacement did not reduce temperature",
    "context": "case-104",
}

def application_verifier(candidate):
    # Replace with the host application's actual evidence checks.
    return candidate["evidence"].startswith("coolant level measured")

brain.record_verified_feedback(feedback, application_verifier)
```

Trust boundary: the application-supplied callback is responsible for
independent verification. A callback that simply returns `True` does not
make arbitrary claims true. The method does not autonomously diagnose errors,
extract lessons, or prove that a lesson generalizes; it provides a safe,
auditable ingestion and retrieval mechanism for externally verified feedback.
The new unit tests cover persistence after restart, retrieval into model
context, rejection, strict boolean verification, idempotency, and host
authorization. They are run by the existing Python CI matrix.
