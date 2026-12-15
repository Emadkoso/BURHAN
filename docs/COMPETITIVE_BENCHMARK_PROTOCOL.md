# SENTIENCE Competitive Benchmark Protocol

Status: protocol specification; no competitor win/loss claims are made by this document.

## 1. Purpose

Compare SENTIENCE with systems that overlap in NPC decision-making, cognitive state, or conversational character capabilities. The benchmark must not collapse unlike products into a single leaderboard. It reports capability-specific evidence and marks unavailable or inapplicable measurements explicitly.

## 2. Comparison cohorts

### Cohort A — direct behavioral / decision-system comparators
- SENTIENCE (subject under test)
- Thespis SDK (pinned adapter version: 0.6.0 in the current repository protocol)
- Unreal Engine AI systems (Behavior Trees / StateTree / AI Perception), evaluated as a composed implementation, not as a single library
- AI Toolkit (only after the exact upstream repository, release/commit, license, and runnable API are pinned)

### Cohort B — epistemic / state-layer comparator
- GhoCentric CMI / Ghost (pinned engine version: 1.12.0 in the current repository protocol). State replay is in scope; native NPC action-policy parity is out of scope unless a native policy is independently identified and documented.

### Cohort C — generative / conversational character platforms
- NVIDIA ACE
- Convai

These are not direct substitutes for a deterministic local NPC decision SDK. Evaluate them on dialogue, perception, tool/action integration, memory behavior, deployment constraints, and cost/latency where public access and repeatable instrumentation permit. Never infer absence of a feature from missing public documentation.

## 3. Evidence statuses

Every system × dimension cell must use exactly one status:
- PASS: preregistered acceptance criteria met with retained raw artifacts.
- FAIL: test ran and acceptance criteria were not met.
- NOT_VERIFIED: no sufficient executable evidence, missing artifact, inaccessible product, or unpinned version.
- OUT_OF_SCOPE: the dimension does not apply to the system's documented role; rationale required.
- NOT_COMPARABLE: measurements exist but differ in semantics or instrumentation and cannot fairly be ranked.

A marketing page, product description, screenshot, or feature checklist is not a benchmark result.

## 4. Common scenario suite

Each scenario is versioned JSON and has a canonical seed, world state, agent roles, observation sequence, action space, expected invariants, and scoring rubric. The same scenario intent is mapped through a system-specific adapter. Adapters must publish any unsupported field rather than silently dropping it.

Required scenario families:
1. Honest report vs deceptive report; measure false-belief resistance and correct belief revision.
2. Conflicting witnesses with unequal trust; measure evidence attribution and calibration.
3. Partial observation followed by new evidence; measure belief update and uncertainty.
4. Memory retrieval after distractor events; measure precision, recall, and temporal relevance.
5. Goal conflict / homeostasis; measure action validity and constraint satisfaction.
6. Stuck or blocked navigation; measure recovery and progress.
7. Save / restore / continuation; measure exact state and decision replay where supported.
8. Long-horizon episode; measure state growth, memory retention, and degradation.
9. Dialogue and tool use; Cohort C only, with equivalent user intent and separately reported human-rated quality.

The existing preregistered Liar Test is retained as one scenario family; its existing report must not be described as a completed 27-cell competitive benchmark unless all cells and all systems are actually represented in the artifact.

## 5. Metrics and definitions

| Dimension | Primary metric | Required controls |
|---|---|---|
| Deception resistance | correct rejection / acceptance rate; false acceptance rate | same evidence, trust priors, and ground truth |
| Belief quality | Brier score or log loss where calibrated probabilities exist | calibration protocol; otherwise NOT_COMPARABLE |
| Decision quality | task success and constraint violations | same action affordances and scenario scoring |
| Replay | exact state and decision fingerprint equality | fresh process, serialized checkpoint, fixed suffix |
| Latency | p50 / p95 / p99 decision latency | same hardware class, warm-up, repetitions, timer boundaries |
| Memory | peak and steady-state resident memory | same process boundary and workload |
| Scalability | throughput and tail latency across 1 / 10 / 100 / 1,000 agents | same hardware, agent behavior, and observation rate |
| Integration | engineer-hours to first working scenario; integration defects | same engineer skill assumptions and documented setup |
| Dialogue (Cohort C) | blinded human rubric + task completion | identical prompts, tool permissions, model/version disclosure |

Report raw samples, repetitions, confidence intervals, hardware, OS, runtime, package versions, configuration, and artifact hashes. Do not convert unlike metrics into one composite score unless weights are preregistered and sensitivity analysis is included.

## 6. Fairness rules

- Pin exact versions, commits, model identifiers, licenses, and dependency hashes.
- Use the strongest documented supported configuration for each system; disclose configuration effort.
- No hidden model calls in a test described as offline or deterministic.
- Do not penalize a system for an explicitly out-of-scope capability.
- Do not treat a missing adapter or inaccessible product as a zero score.
- Separate native product capability from host-provided scaffolding.
- Publish failed runs and exclusions, not only successful samples.
- Preserve raw JSON traces and exact commands needed to reproduce each run.

## 7. Adapter contract

Each adapter must:
1. Declare system name, exact version/commit, runtime, license, and feature map.
2. Accept canonical scenario JSON and return a structured capability report.
3. State unsupported fields and transformations explicitly.
4. Export native state / decisions without semantic normalization.
5. Expose timing and memory boundaries separately from semantic payloads.
6. Run offline when the test claims offline; network and subprocess attempts must be audited.
7. Include adapter conformance tests and at least one positive control proving the harness can detect an intentionally incorrect result.

## 8. Acceptance gates

A comparison release is publishable only when:
- all included systems have pinned versions and reviewed adapters;
- scenario mappings and scoring rules are preregistered;
- all required cells are populated with one of the statuses above;
- missing evidence remains NOT_VERIFIED;
- at least three independent repetitions exist for performance measurements (more for noisy systems);
- artifacts, logs, and environment manifests are retained;
- a reviewer can reproduce the result from the published commands.

## 9. Current evidence boundary

The repository's SENTIENCE / Thespis / Ghost SR-2 and cross-platform work is separate from this broader competitive benchmark. A successful three-platform parity test proves parity for the specified fixture and surfaces only. It does not prove behavioral superiority, production performance, or feature equivalence against Unreal Engine, AI Toolkit, NVIDIA ACE, or Convai.

Initial implementation order:
1. Finish and verify the existing three-platform parity gate.
2. Add deterministic Decision Replay for SENTIENCE and Thespis.
3. Build the common scenario adapter contract and run conformance controls.
4. Add Unreal / AI Toolkit adapters only after exact targets and licenses are pinned.
5. Run Cohort C separately with declared service/model versions and cost controls.
6. Publish capability-specific scorecards, not a universal winner claim.
