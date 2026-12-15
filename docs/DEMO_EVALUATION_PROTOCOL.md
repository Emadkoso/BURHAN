# SENTIENCE NPC Brain — Reproducible Demo and Comparative Evaluation Protocol

**Status:** evaluation protocol; not a claim that a demo run has been completed  
**Target first integration:** Unity, one NPC archetype, one bounded gameplay scenario  
**Owner:** project team and participating design partner  
**Rule:** agree the scenario, metrics, exclusions, and acceptance thresholds before collecting results.

## 1. Purpose

Determine whether SENTIENCE provides a measurable advantage over the customer's existing NPC implementation for one specific gameplay problem.

This is not a contest to prove SENTIENCE is universally better than Behavior Trees, GOAP, or another architecture. A simple hand-authored Behavior Tree may be the best solution for a stable, narrow behavior.

## 2. Demo boundary

The first demo must be deliberately small:

- One NPC archetype.
- One bounded gameplay scenario with a clear start and terminal condition.
- One existing customer baseline controller (for example, their current Behavior Tree).
- SENTIENCE connected as a decision layer through the existing documented integration path.
- The same game-side executor, movement/physics implementation, permissions, and fallback policy for both arms wherever technically possible.
- No network LLM dependency in the NPC Brain decision path.
- No unrelated visual polish, extra features, or behavior changes during the measurement phase.

The host game remains authoritative. SENTIENCE proposes a decision; the host validates and executes it, then reports the actual outcome.

## 3. Pre-registration sheet

Complete and freeze this sheet before the first scored run.

| Field | Required entry |
|---|---|
| Game and engine version | Exact Unity editor/runtime version and project commit |
| SENTIENCE version | Exact repository commit, SDK/package version, build configuration |
| Baseline version | Exact baseline controller commit and configuration |
| Target hardware | CPU, GPU, RAM, OS, architecture, power/performance mode |
| NPC scenario | Written scenario, map/level, initial state, objective |
| Observation contract | Exact fields and update frequency provided to each controller |
| Action contract | Allowed actions, parameters, validation and fallback rules |
| Seeds | Predeclared list; same seed paired across both systems |
| Warm-up | Fixed warm-up policy, excluded from scored results |
| Repetitions | Predeclared number of paired runs per seed |
| Exclusions | Exact crash, infrastructure, and invalid-run rules |
| Acceptance thresholds | Customer-approved thresholds for quality, latency, stability, and integration cost |

Do not change the scenario, seeds, thresholds, or scoring rules after seeing comparative results. If a change is unavoidable, record it as a new experiment version and rerun both systems.

## 4. Fair comparison procedure

1. Freeze the baseline controller and scenario.
2. Verify that both systems receive equivalent observations and have the same action permissions.
3. Keep the executor, movement, physics, animation, and environment fixed.
4. Run a smoke test for both arms; smoke tests are not scored.
5. Execute paired runs using the same seeds and initial states.
6. Alternate or randomize which system runs first to reduce order and thermal bias.
7. Record every run, including failures, fallbacks, timeouts, and invalid runs with a reason.
8. Do not silently discard bad outcomes. Publish excluded runs and the predeclared exclusion reason.
9. Repeat the experiment after any code or configuration change; never combine results from different versions without labeling them.

## 5. Metrics

### Behavior and task outcome

- Task success rate.
- Objective completion time.
- Invalid or impossible action rate.
- Stuck/recovery rate.
- Safety-rule or permission violations.
- Fallback activation rate.
- Outcome consistency across repeated identical seeds.

### Runtime cost

- Decision latency: median, p95, and maximum.
- CPU time attributable to the decision layer.
- Memory attributable to the decision layer.
- Allocation/GC pressure where applicable.
- Frame-time impact measured in the actual game loop.

Do not translate a microbenchmark into FPS or supported NPC capacity. Measure the integrated game on the target hardware.

### Developer cost

- Initial integration hours.
- Time to implement the scenario.
- Time to diagnose seeded failures.
- Number of custom glue-code lines or integration components, reported with context.
- Ongoing tuning effort and maintenance burden.

### Observability

- Whether the decision can be reconstructed from recorded inputs and configuration.
- Whether the diagnostic output identifies the relevant state/evidence.
- Whether the host can distinguish proposed, rejected, executed, and failed actions.
- Whether logs are complete enough to reproduce a failure.

## 6. Analysis and reporting

For each metric, report:

- Raw run count and valid/invalid/excluded counts.
- Per-seed paired results.
- Median and p95 for latency/time metrics.
- Mean and spread where appropriate; do not report averages alone for skewed latency.
- Confidence intervals or an appropriate paired statistical analysis when the sample size supports it.
- Hardware, software versions, settings, and exact commits.
- Known confounders and missing measurements.

For task success, show numerator and denominator (for example, successful runs / scored runs), not a rounded percentage alone. For latency, include the distribution or raw per-run data where possible.

A result is **inconclusive** if the sample is too small, the arms do not receive equivalent inputs, the executor differs materially, or a major confounder remains.

## 7. Decision rule

Before the test, the design partner chooses the minimum acceptable outcome. Example decision categories:

- **Adopt for this scenario:** all mandatory quality and safety thresholds pass, and the measured benefit justifies runtime and integration cost.
- **Continue limited evaluation:** promising evidence exists, but one or more pre-agreed thresholds or evidence requirements remain unresolved.
- **Do not adopt:** the baseline is equivalent or better for the measured need, or SENTIENCE fails a mandatory requirement.

Do not claim universal superiority from a single NPC scenario. A positive result supports only the tested scenario, engine version, hardware, and configuration.

## 8. Demo run sheet

Use one row per run. Keep the raw log or artifact for every row.

| Run ID | System | Commit/config | Seed | Result | Decision latency | Fallbacks | Invalid actions | Notes/artifact |
|---|---|---|---|---|---:|---:|---:|---|
| D-001 | Baseline | TBD | TBD | Not run | — | — | — | — |
| D-002 | SENTIENCE | TBD | TBD | Not run | — | — | — | — |

The rows above are a blank template, not measured results.

## 9. Required demo deliverables

A completed design-partner evaluation should produce:

1. A runnable demo project or reproducible integration instructions.
2. Frozen baseline and SENTIENCE configuration/commits.
3. Scenario definition, observation/action contract, and seed list.
4. Raw logs and per-run results.
5. A comparison report with the metrics above.
6. A list of known limitations and failed cases.
7. A written adopt / continue / do-not-adopt recommendation tied to the pre-agreed thresholds.

## 10. Current status

This document defines the next evidence-gathering step. It does not mean a customer demo has been packaged, the comparison has been executed, or SENTIENCE has outperformed a baseline.

Before describing a demo as available, verify the exact Unity project, package contents, setup steps, target Unity version, clean-machine import, and a complete end-to-end run. Before describing comparative performance, attach the raw artifacts and identify the exact tested commits and hardware.
