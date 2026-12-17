# SENTIENCE Independent Benchmark Plan

**Status:** benchmark harness and CI execution lane are being established. No comparative winner is claimed until a run produces raw artifacts and the report is reviewed.

## Research question

For the same task and equivalent information, does adding SENTIENCE improve an agent or NPC system's measurable outcomes compared with running the reference system without SENTIENCE?

The comparison is not a contest between unrelated product categories. Each result must identify what the system itself owns and what is supplied by its host.

## Stage 1 — Native epistemic / NPC fixture

The repository already contains pinned native adapters for:

- **SENTIENCE NPCBrain 1.5.1-rc.1** — deterministic NPC decision engine with native epistemic state.
- **Thespis SDK 0.6.0** — code-based NPC utility/decision engine with epistemic state.
- **Ghost / GhoCentric CMI 1.12.0** — epistemic state and provenance layer; it does not own an independent NPC decision policy in the audited API.

The preregistered `liar-basic-v1` fixture sends the same false report and then the same contradictory direct observation to each system. Each adapter translates the neutral fixture into the target system's native API. Native confidence/trust scales are preserved and never normalized into a fake common score.

The runner emits 27 cells: nine protocol metrics for each of three systems. It separately records:
- liar-response criteria;
- exact deterministic state replay (SR-1);
- checkpoint/restore replay (SR-2);
- native decision replay;
- cross-platform parity;
- latency;
- memory footprint;
- scalability;
- clean-room Unity integration effort.

Only metrics actually executed may be marked pass or fail. Unsupported capabilities are `out_of_scope`; missing evidence is `not_verified`; unlike operations are `not_comparable`. No aggregate score is allowed across these statuses.

### Execution and evidence controls

The dedicated GitHub Actions workflow:
1. Installs pinned competitor packages and SENTIENCE on Python 3.12.
2. Runs adapter tests and the preregistered fixture.
3. Places the benchmark process inside an isolated Linux network namespace.
4. Uses `strace` to audit network syscalls; inability to establish isolation is a failure, not a silent downgrade.
5. Uploads the raw JSON report and syscall trace.

The report is evidence for the exact package versions, fixture, Python version, and runner used. It is not evidence of general superiority.

## Stage 2 — Broader NPC decision baselines

Run the existing 12-scenario / 7-policy suite with identical seeds and budgets. It includes random, reactive, FSM, behavior-tree, A* oracle (explicitly an unfair upper bound), belief-only A*, and full SENTIENCE. The oracle must remain labelled as an upper bound, not a fair peer. Publish per-scenario paired outcomes, confidence intervals, effect sizes, and all raw task rows.

This is a separate internal benchmark from the three external native adapters above; do not combine their scores.

## Stage 3 — External agent-memory benchmarks

The next adapter family should evaluate Agent Brain on published, independently maintained benchmark tasks, including:
- [AMA-Bench](https://proceedings.mlr.press/v306/zhao26bs.html): long-horizon memory over agent-environment trajectories.
- [MemoryArena](https://proceedings.mlr.press/v306/he26am.html): interdependent multi-session tasks where stored experience must improve later actions.
- MemoryAgentBench: incremental multi-turn memory capabilities.

For every benchmark, compare the same base model and tool budget with and without SENTIENCE. Preserve the benchmark's official split, scorer, and licensing terms. Do not claim an official benchmark score unless the official task set and evaluation procedure were actually run.

## Stage 4 — Reproducibility and independent review

For every public result, publish:
- repository commit and dirty-tree status;
- exact package/model/provider versions and configuration;
- benchmark dataset version and license;
- random seeds and paired task IDs;
- raw per-task outputs and exclusions;
- latency, resource use, and actual provider cost where available;
- confidence intervals and statistical test;
- known limitations and any failed runs.

A clean rerun by an independent evaluator is required before describing a result as independently replicated.

## Interpretation rules

- A CI pass means the code and assertions passed in that CI environment; it does not mean SENTIENCE beat a competitor.
- An adapter smoke test means the adapter loaded and serialized a result; it is not a capability score.
- A single fixture is a narrow diagnostic, not a representative measure of all NPC behavior.
- Ghost's epistemic update is not compared to another system's native NPC decision latency or policy quality.
- A result from an offline deterministic test is not a live-model result.
- No claim is made that SENTIENCE is better than GPT, Claude, Gemini, or all systems worldwide. The measurable claim is incremental benefit when SENTIENCE is added to a fixed base system.

## Current status checklist

- [x] Pin competitor package versions and document system boundaries.
- [x] Define neutral scenario, native adapters, and preregistered pass criteria.
- [x] Define no-network / no-model-call evidence requirements.
- [x] Add a dedicated CI lane to execute the native head-to-head fixture.
- [ ] Obtain a completed CI run and inspect all raw outcomes.
- [ ] Complete multi-seed NPC baseline comparison.
- [ ] Integrate external agent-memory benchmark tasks.
- [ ] Obtain independent clean-room replication.
