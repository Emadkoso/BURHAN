# Covenant ABI v2 — Shared Witness and Verification Contract

**Status:** specification plus a partial Python reference implementation (`sentience/covenant.py`) for record-only observation, proposal, provenance verdicts and hash-chain auditing. The complete ABI, host enforcement gateway and safety certification are not implemented.
**Target branch:** `research/robotics-benchmark-v1` (PR #118).
**Compatibility:** additive. Existing NPC Brain, Universal Agent Brain, C ABI and embodied-adapter APIs remain unchanged until an implementation passes the migration gates.

## 1. Architectural rule

SENTIENCE does not provide one universal planner or one universal action type.

Each domain adapter owns domain-specific interpretation, planning and candidate selection:

- NPC adapter: game-world actions and game-engine semantics.
- Agent adapter: application/tool actions and application semantics.
- Robot adapter: bounded robotics intents interpreted by a separately qualified host/controller.
- Aerial adapter: mission-level intents interpreted by a separately qualified aviation/flight stack.

The Covenant Kernel provides a common **witness, evidence assessment, invariant verification and audit service**. It does not generate domain plans, choose actuator setpoints, or execute actions.

The kernel may return `ALLOW`, `REJECT` or `REVISE`. A separate host-owned execution gateway MUST enforce the verdict. If an adapter can bypass that gateway, the system cannot claim enforced verification.

## 2. Trust boundaries and responsibilities

| Component | Owns | Must not claim |
|---|---|---|
| Domain adapter | Domain observations, planning, candidate action, domain constraints | That its own claims are independently verified |
| Covenant Kernel | Canonical records, provenance checks, configured invariants, verdict and audit event | That it understands every domain's physics or semantics |
| Host execution gateway | Authentication, policy enforcement, stale/replay checks, permission to dispatch | That ALLOW guarantees success or physical safety |
| Domain controller/runtime | Actual execution and authoritative outcome telemetry | That a requested action necessarily completed |
| Audit store | Durable retention, integrity verification, access controls | Absolute immutability merely because a hash exists |

**Critical distinction:** the kernel is not the planner or final domain authority. The host gateway is the enforcement point for kernel verdicts. Domain-specific safety remains the responsibility of qualified domain controllers and operators.

## 3. Common envelope

Every message crossing the Covenant boundary uses a versioned envelope:

```text
CovenantEnvelope {
  abi_version: uint16,
  schema_version: uint16,
  session_id: bytes,
  adapter_id: string,
  domain: string,
  sequence: uint64,
  event_id: bytes,
  correlation_id: bytes,
  monotonic_time_ns: uint64,
  wall_time_utc: optional string,
  payload_type: enum,
  payload: typed_payload
}
```

Requirements:

- `abi_version` identifies binary calling/layout compatibility; `schema_version` identifies payload semantics.
- Sequence numbers are monotonic within a session. Duplicate, stale, or out-of-order events are rejected or explicitly classified.
- The host supplies monotonic time. Wall-clock time is diagnostic and must not be used alone for ordering.
- Unknown required fields, unsupported versions, malformed payloads and invalid numeric values fail closed.
- Domain payloads are typed/versioned. An untyped arbitrary dictionary is not a stable ABI contract.
- Strings and collections have explicit maximum lengths; numeric ranges and units are schema-defined.

## 4. Contract A — Observation (Witness)

An adapter submits observations and their provenance. Observations are facts asserted by a source, not automatically facts about the world.

```text
Observation {
  observation_id: bytes,
  source_id: string,
  source_kind: SENSOR | MODEL | TOOL | MEMORY | HUMAN | SIMULATOR,
  source_timestamp: optional string,
  observed_sequence: uint64,
  content_type: string,
  content_schema_version: uint16,
  content: typed_bytes,
  provenance: {
    origin_id: string,
    transformation_chain: list<string>,
    integrity_status: UNKNOWN | VERIFIED | FAILED
  },
  declared_confidence: optional float,
  calibration_profile_id: optional string
}
```

Rules:

- `declared_confidence` is an untrusted source-provided estimate, not calibrated truth.
- Calibrated reliability is maintained separately by the kernel and is scoped to source, task class, domain and time window.
- Missing provenance is represented as unknown; it is never silently upgraded to trusted.
- The kernel records the observation and reports schema/provenance findings. It cannot independently prove sensor truth merely from the submitted payload.

### Scope separation: Provenance, Trust and Truth

These are independent assessments and MUST remain separately measurable:

- **Provenance** answers where an observation came from and whether its recorded reference chain is structurally intact. In this implementation, `verify()` follows `observation_id` references and their `parent_observation_ids`. A cycle is an invalid chain and produces `REJECT`.
- **Trust** estimates a source's historical reliability. Covenant `verify()` does **not** query `EvidenceTracker`, source-trust scores, or calibration history. A prior failed claim from source X does not automatically taint a later observation from X through this Provenance check. Trust calibration is a separate, optional layer and is not part of this implementation slice.
- **Truth** asks whether the claim's content corresponds to reality. A structurally intact Provenance chain, even one whose observations are marked `VERIFIED`, does not establish semantic or real-world truth. `ALLOW` is not a truth verdict.

The current Python proposal contract defines `evidence_refs` as references to existing `observation_id` values in the same session. They are not `claim_id` references. Passing a claim identifier that is not an observation identifier is rejected when the proposal is created. Cross-claim traversal is not part of this contract.

Do not combine Provenance status, historical source Trust, and claim Truth into one score or one `ALLOW` meaning. Any future Trust or Truth layer requires its own contract, calibration/evaluation protocol, and independently reported metrics.

## 5. Contract B — Decision proposal (Witness)

The adapter submits its own proposed decision before the host dispatches it.

```text
DecisionProposal {
  decision_id: bytes,
  based_on_observation_ids: list<bytes>,
  action_type: string,
  action_schema_version: uint16,
  action_payload: typed_bytes,
  rationale: optional string,
  evidence_refs: list<bytes>,
  expected_outcome_schema: optional string,
  expected_outcome: optional typed_bytes,
  adapter_confidence: optional float,
  constraints_profile_id: string
}
```

Rules:

- The proposal is authored by the adapter; the kernel does not invent or optimize it.
- Evidence references must resolve to observations available in the same authorized session or explicitly authorized memory scope.
- The action schema is domain-owned. A grid move, software tool call and robot motion intent are not coerced into a fake universal action structure.
- Rationale and confidence are explanatory metadata, not proof of correctness.
- The proposal is not executable merely because it has been recorded.

## 6. Contract C — Verification verdict (Tabayyun / Mizan)

The kernel evaluates the proposal against configured, versioned checks.

```text
Verdict {
  verdict_id: bytes,
  decision_id: bytes,
  status: ALLOW | REJECT | REVISE | INDETERMINATE,
  checks: list<{
    invariant_id: string,
    result: PASS | FAIL | UNKNOWN | NOT_APPLICABLE,
    evidence_refs: list<bytes>,
    explanation_code: string
  }>,
  required_adapter_response: NONE | REPLAN | REQUEST_HUMAN_REVIEW | ABORT,
  policy_profile_id: string,
  kernel_version: string
}
```

Rules:

- `ALLOW` means only that the configured checks passed on the supplied, available evidence. It is not a guarantee of safety, correctness, feasibility or successful execution.
- `REJECT` means the host execution gateway must not dispatch that proposal.
- `REVISE` asks the adapter to submit a new proposal; it does not authorize the old one.
- `INDETERMINATE` is used when evidence, schema, freshness or policy is insufficient. The default host response is no dispatch.
- The kernel may check generic invariants (schema validity, provenance availability, freshness policy, decision/observation linkage and auditability). Trust calibration is outside the current Provenance verifier and must not be inferred from its verdict. Domain-specific physical limits must be supplied and enforced by a qualified domain safety layer.
- No universal numerical safety threshold is assumed across NPCs, agents, ground robots and aerial systems.

## 7. Contract D — Audit record (Kitab)

Every accepted observation, proposal, verdict, gateway dispatch decision and reported outcome produces a linked audit event.

```text
AuditEvent {
  audit_sequence: uint64,
  event_id: bytes,
  previous_event_hash: bytes,
  envelope_hash: bytes,
  event_kind: OBSERVATION | PROPOSAL | VERDICT | DISPATCH | OUTCOME | ERROR,
  session_id: bytes,
  adapter_id: string,
  decision_id: optional bytes,
  verdict_id: optional bytes,
  outcome_ref: optional bytes,
  kernel_version: string,
  policy_profile_id: string,
  event_hash: bytes
}
```

Integrity requirements:

- Events form a hash chain over canonical serialization.
- The audit store uses append-only permissions and periodic signed checkpoints anchored outside the writer's control.
- Verification detects alteration, deletion within an anchored segment, reordering and broken links.
- Hash chaining alone does not make storage immutable; access control, retention, backup and independent checkpointing are required.
- Sensitive payloads may be stored by protected reference with access controls; the audit event still records content hashes and provenance metadata.

## 8. Adapter obligations

Each adapter MUST:

1. Submit all decision-relevant observations that cross the declared integration boundary, with provenance and freshness metadata.
2. Submit a proposal before requesting dispatch.
3. Treat `REJECT`, `REVISE` and `INDETERMINATE` as non-authorization to dispatch the original proposal.
4. Replan after rejection/revision where appropriate, or stop/request human review.
5. Report actual host/controller outcomes, including failure, interruption, cancellation and timeout.
6. Declare unsupported capabilities, omitted data, timing limits and domain assumptions.
7. Prevent duplicate/replayed decision IDs and bind each proposal to the observations on which it depends.

The adapter's acceptance of a verdict is not sufficient enforcement. The host execution gateway MUST independently verify the verdict-to-proposal binding, session, freshness, authorization and one-time dispatch state.

## 9. Portability and determinism claims

The portability claim is **same kernel semantics and same conformance contract**, not same domain decisions or same performance.

For identical canonical input bytes, kernel build, policy profile, calibration state and deterministic configuration, the kernel's generic validation and verdict computation should be reproducible. If time, external state or probabilistic services affect a result, those dependencies must be explicit in the audit record; deterministic replay must not be claimed.

Domain adapters are expected to produce different proposals. The kernel is not required to return the same verdict for semantically different action schemas or domain policies.

## 10. Acceptance tests

The following are proposed gates, not achieved results:

| Gate | Acceptance evidence |
|---|---|
| ABI compatibility | Version/layout tests; old ABI regression suite unchanged |
| Contract conformance | Same malformed-input, provenance, freshness, linkage and verdict semantics across NPC, Agent and simulated embodied adapters |
| Enforcement | Gateway tests prove rejected, revised, indeterminate, stale and replayed proposals are not dispatched |
| Audit integrity | Tamper, deletion, reorder, broken-chain and checkpoint-verification tests |
| Deterministic replay | Same canonical inputs and frozen state reproduce generic kernel results |
| Coverage | Every event crossing the declared boundary is accounted for; scope and exclusions are documented |
| Domain validity | Separate domain-owned test suites and safety review; no cross-domain numerical score is assumed |
| Portability | One unchanged kernel binary/package is consumed by multiple adapters on a supported target, with recorded hashes and configuration |

A finite test with zero observed violations is evidence about that test scope only. It is not a universal proof of zero risk.

## 11. Rollout plan

1. Freeze and document existing APIs and regression baselines.
2. Implement language-neutral schemas and conformance fixtures before changing runtime behavior.
3. Add a compatibility wrapper around the existing embodied Observe/Decide/Feedback lifecycle.
4. Integrate NPC and Agent in shadow/record-only mode first; compare records without changing their execution.
5. Add the host enforcement gateway and prove fail-closed behavior before allowing verdicts to gate dispatch.
6. Demonstrate one unchanged kernel package across NPC, Agent and simulated robot adapters.
7. Treat aerial-domain work as a separate, simulation-only research track until independently reviewed. This specification does not define flight-control logic, actuator commands, or operational deployment procedures.

## 12. Implementation status and permitted claims

The current implementation slice is Python-only and record/verification-only. It adds bounded JSON payload handling, observation/proposal linkage, conservative provenance outcomes (including bounded parent-reference chains), and a hash-chained audit sequence. SQLiteAuditStore persists audit-event metadata and verifies after reopening. It can create and verify HMAC-signed head checkpoints when the caller supplies a secret key; the caller must store both key material and checkpoint outside the SQLite writer's control. The repository test simulates this independent trust boundary and proves that rewriting event 50 plus recomputing hashes through event 100 leaves a locally valid chain but fails comparison with the prior trusted checkpoint. This test does not itself provide an external production service, key custody, rotation, backup or availability. SQLite triggers still only block ordinary UPDATE/DELETE operations. The store does not persist full observation/proposal payloads, restore the kernel's in-memory decision state, or provide deterministic replay. Calibrated source reliability, full freshness policy, the complete host execution gateway and stable C ABI remain unimplemented. A Python latency microbenchmark and frozen Shadow Mode criteria are provided; their results must be measured and reviewed before any enforcement claim.

The C ABI contracts below remain a target specification; no claim is made that the Python reference is a stable binary ABI or that NPC/Agent execution is currently gated by its verdicts.



The repository currently contains separate NPC, Agent and embodied execution paths. The embodied adapter is not yet proof that the NPC and Agent runtimes share one kernel. The current robotics evidence is simulation-only.

Until the acceptance gates pass, the accurate description is:

> SENTIENCE is a multi-runtime cognitive platform developing a shared witness, verification and audit kernel behind domain-specific adapters.

Do not claim "one universal kernel proven across domains", "100% audit coverage", "92/100 trust accuracy in every domain", "zero hazards universally", or production readiness without the corresponding scoped test evidence.

## 11. Approved Truth Verifier contract — next phase (not implemented here)

The next implementation phase uses **Discovery as the runtime mode** and **Comparison only as an evaluation method**. This section freezes the three approved boundaries before implementation; it does not add Truth Verifier code to this Provenance PR.

### 11.1 Evidence sufficiency — calibrated threshold policy

Use the domain-calibrated threshold model (Option A), not a universal evidence-count rule.

- The domain evidence evaluator computes a calibrated support score `p` in `[0, 1]` for the claim, using the supplied evidence and a versioned domain/task calibration profile.
- The score MUST be computed by the verifier/evidence evaluator from evidence features. Adapter-declared confidence, source-trust scores, and provenance status MUST NOT be treated as the Truth score.
- Default thresholds for a calibrated score: TRUE when `p >= 0.75`; FALSE when `p <= 0.25`; UNKNOWN between those thresholds. These defaults are not permission to use an uncalibrated score.
- A versioned domain/task profile MAY override both thresholds. The TRUE threshold MUST be greater than the FALSE threshold. Candidate values such as Robot TRUE ≥0.85 or Agent TRUE ≥0.70 are examples only; they MUST NOT be enabled or described as calibrated until validated on independent, domain-specific labeled data.
- Missing calibration, stale or malformed evidence, unresolved material conflict, or out-of-distribution evidence MUST yield UNKNOWN rather than silently using the default as if calibrated.
- Thresholds and calibration profile IDs/versions MUST be recorded with each verdict. Provenance and Trust remain separate inputs and separate metrics.

These thresholds are an initial operating policy, not a claim that 0.75 or 0.25 is universally optimal. Calibration and error rates MUST be reported per domain and task class.

### 11.2 Reference truth for Comparison evaluation

Comparison is an evaluation protocol, not the production inference path.

- Synthetic fixtures are for unit and regression tests only. Their results MUST be reported as synthetic contract-test results and MUST NOT be pooled with live-domain accuracy.
- The primary evaluation set MUST consist of frozen, versioned task traces captured from the relevant real runtime (for example, an actual game environment or an actual Agent application).
- Reference labels MUST be independent of the Truth Verifier output. Prefer authoritative environment state or system-of-record/tool logs where those are genuinely authoritative for the claim. Where no authoritative machine reference exists, use two independent human annotators and a documented third-party adjudication process for disagreements.
- Record dataset version, domain, task class, sample count, label source, annotator agreement/adjudication, exclusions, and UNKNOWN handling. Report per-domain results; do not claim universal or cross-domain accuracy from a pooled score.
- The evaluator MUST NOT use the verifier's own prediction as a reference label or select cases after seeing the verifier result.

### 11.3 EvidenceBundle trust boundary

The Truth Verifier evaluates the evidence it receives; it does not independently establish that the adapter, sensor, tool, or upstream system is honest.

- An EvidenceBundle carries the claim linkage, evidence payload/references, evidence type, source identity/kind, capture sequence/time, freshness metadata, provenance references, and any available authentication/attestation metadata.
- The verifier validates bundle schema, linkage, freshness, provenance references, and declared authentication state before semantic assessment.
- Adapter-declared confidence is untrusted metadata. A structurally valid bundle is not proof that its contents are true.
- If the required source authentication or evidence integrity is absent, invalid, or outside the verifier's capability, the result MUST be UNKNOWN (or input rejection where the bundle is malformed); the verifier MUST NOT present the result as independently authenticated truth.
- The public claim MUST state: **Truth Verifier assesses whether supplied evidence supports or contradicts a claim, conditional on the authenticity and correctness of the EvidenceBundle supplied by the domain adapter. It does not independently prove that the adapter or its sensors/tools are truthful.**

### 11.4 Runtime interface and verdict semantics

The runtime interface is Discovery-first and requires an explicit EvidenceBundle:

```python
class TruthVerdict(Enum):
    TRUE = "evidence supports"
    FALSE = "evidence contradicts"
    UNKNOWN = "evidence insufficient"

class TruthVerifier(ABC):
    @abstractmethod
    def verify(self, claim: Claim, evidence: EvidenceBundle) -> TruthVerdict:
        ...
```

TRUE means the calibrated evidence assessment supports the claim at or above the configured domain threshold; FALSE means it contradicts the claim at or below the configured lower threshold; UNKNOWN means evidence, authenticity, calibration, or agreement is insufficient. None of these is an assertion of absolute truth.

The implementation phase and its Shadow evaluation MUST report synthetic contract tests separately from real-runtime task traces. Trust calibration is not merged into this interface or verdict.

