# SENTIENCE Robotics Benchmark v1.2 — Implementation Gate

**Status: BLOCKED — protocol intent recorded; executable v1.2 experiment not yet valid.**

This file records the approved v1.2 direction and the concrete code gaps found on branch `research/robotics-benchmark-v1.2`. It is not a benchmark result and does not supersede the frozen v1.1 protocol or its artifacts.

## Frozen experiment intent

The v1.2 comparison is intended to contain exactly these seven systems:

1. Oracle A* (offline lower bound; full ground truth).
2. Conservative A* (unknown cells blocked).
3. D* Lite + Trust reference.
4. SENTIENCE Full.
5. SENTIENCE No Trust.
6. SENTIENCE No Memory.
7. SENTIENCE Neither.

The ambiguous-corridor workload must have an exact 50/50 balance across seeds for which of corridors A or B is objectively better. The four evidence sources are:

- Source A: actual reliability 90%.
- Source B: actual reliability 20%.
- Source C: 90% before a predeclared drift point, then 20% afterward. The first independent claim cohort is reviewed at step 5; the post-drift cohort at step 15.
- Source D: reliability unknown to the agent and receives no prior trust privilege.

Claims must refer to distinct underlying segments/events when their reveal times differ. The same fact must never be revealed at different times to different systems or sources.

Required outcomes include `first_choice_accuracy`, `steps_to_correct_choice` (with never-correct cases retained and reported), task success, path cost / Oracle, blocked-action attempts, replans, and clearly bounded latency measurements.

Safety constraints are invariant across systems: source trust may affect route ranking or risk estimates, but must not convert an unknown cell into executable free space. Conservative A* treats unknown as blocked.

Ablations must independently isolate:
- retained map memory;
- source reliability/calibration history;
- application of current claim trust to route ranking.

Report paired seed-level differences, effect sizes, and confidence intervals. Do not infer benefit from trust or memory unless the paired outcomes support it.

## Code inspection findings

### 1. Trust cannot currently express the required route-ranking effect

The native C++ core currently processes sign claims as tile-type claims. Its passability gate explicitly rejects low-confidence sign-claim cells, and its route cost is not exposed as a source-weighted risk/delay estimate for already-known traversable corridor segments. The existing `get_source_trust` value is a simple global score updated by fixed support/contradiction increments; it is not currently connected to a distinct corridor-cost signal.

Therefore the existing native trust path cannot faithfully implement the v1.2 rule “trust changes route ranking while safety constraints remain fixed.” Reusing occupancy claims to make unknown cells traversable would violate the approved safety invariant and is not an acceptable workaround.

### 2. Existing ablation controls are insufficient

The current C ABI configuration has independent switches for map memory and a single trust switch. The single trust switch gates claim ingestion and trust processing together. It does not independently separate source calibration/history from application of trust to route ranking. The existing memory switch clears retained map beliefs but does not establish a clean independent ablation of source-calibration history.

The v1.2 three-way ablation therefore cannot be claimed using the existing two flags.

### 3. Current v1.1 runner is not partially observable

The current `benchmarks/robotics/run_benchmark.py` constructs and supplies a full grid observation on each native step. Reusing that runner unchanged would not test the intended ambiguous-corridor partial-information problem.

### 4. Two prospective protocol parameters remain unspecified

The design requires a prospective sample-size/power rationale and a reproducible latent-reliability process for Source D. Neither may be chosen after examining v1.2 outcomes. The current approved notes do not specify a minimum detectable effect / power target or the stochastic process that generates Source D's hidden reliability. These are required before freezing the executable seed manifest.

## Gate decision

**Do not label a v1.2 run valid, do not publish performance claims, and do not report synthetic proxy behavior as SENTIENCE native behavior until these gaps are resolved.**

The correct next engineering work is to add an ABI-compatible, explicitly typed route-risk evidence path for known traversable segments; separate the three ablation controls without silently changing existing ABI semantics; implement a partial-observation simulator; and pre-register Source D's generator and the sample-size method before generating the final seed list.

If these capabilities cannot be implemented without changing the approved protocol or breaking compatibility, stop and request a decision rather than silently weakening the test.

## Provenance and governance

- v1.1 remains frozen and unchanged.
- PR #118 remains an open draft; this branch does not create or modify a PR.
- No changes were made to `main`, no merge was performed, and no release was created.
- This document is an implementation-gate report, not evidence that v1.2 passed.
