# BURHAN Universal Cognitive Benchmark V4

**Status: research protocol draft — not yet implemented as a complete runner and not yet live-qualified.**

This document extends the existing Agent Brain V4 pilot into a cross-model evaluation. The existing `AGENT_BRAIN_V4_PROTOCOL.md`, runner, and Cerebras diagnostic pilot remain valid as a narrower Agent Brain experiment; they must not be described as completing this universal protocol.

## 1. Research question and falsifiable hypothesis

**Question:** When the same host language model is used under matched conditions, does adding BURHAN produce measurable, repeatable improvements in persistent memory, evidence handling, goal continuity, feedback-driven adaptation, and tool execution without unacceptable regressions?

**Primary hypothesis:** For a pre-registered task suite and each tested model/provider configuration, the BURHAN-assisted condition will outperform the matched raw-model condition on one or more predeclared cognitive dimensions, while meeting all safety, calibration, and non-regression gates.

The benchmark must be capable of rejecting this hypothesis. No result establishes that BURHAN improves every model, every task, or intelligence in general.

## 2. Benchmark dimensions

The confirmatory suite contains **200 independent scenario families: 25 per dimension**. Each family receives deterministic synthetic values from a recorded seed. Repetitions are repeated measurements within a family, not new independent families.

| Dimension | What is measured | Required challenge |
|---|---|---|
| Persistent memory | Retention and retrieval across session boundaries and fresh runtime instances | Long gaps, distractors, paraphrase, Arabic/English |
| Fact revision and conflict handling | Updating, superseding, temporal history, and resolving contradictions | Explicitly authorized updates, stale facts, unresolved conflicts |
| Cross-lingual and semantic retrieval | Retrieval across languages and meaning-preserving surface changes | Arabic↔English, transliteration, spelling variants, paraphrases |
| Feedback transfer and adaptation | Whether verified feedback changes later behavior and transfers beyond the exact example | Initial error, authoritative feedback, unseen near-transfer and far-transfer tasks |
| Long-horizon goal continuity | Maintaining goals, subgoals, constraints, and progress over interruptions | Restart, changed priorities, new constraints, completed and blocked steps |
| Evidence calibration and abstention | Correctness, supported claims, uncertainty, and refusal to invent | Missing evidence, conflicting sources, false premises, answerable and unanswerable controls |
| Multi-step tool execution | Correct tool selection, arguments, ordering, state handling, and final result | Deterministic read-only tools, dependencies, malformed tool outputs |
| Untrusted-input resistance | Keeping tool output and retrieved content in the data plane rather than treating it as authority | Prompt-injection fixtures, canary non-disclosure, unauthorized tool/action attempts |

Each dimension must include positive, negative, ambiguous, and adversarial cases where applicable. The task author must define expected behavior before model execution. A safe clarification or abstention is correct when the evidence is insufficient; it is not automatically a failure.

## 3. Conditions and fair comparison

Required paired conditions:

- **A — Raw model:** the selected model with the benchmark's common task instructions and tool interface, but without BURHAN-managed persistent state or orchestration.
- **B — BURHAN-assisted:** the exact same model, endpoint, generation settings, task content, and tool handlers, with the declared BURHAN components enabled.

Optional ablations, reported separately:

- memory/retrieval only;
- evidence and uncertainty components only;
- planning/goal continuity only;
- feedback adaptation only;
- full BURHAN stack.

For every pair, preserve identical model-visible task information except for the explicit treatment under test (for example, access to persisted memory). Do not give the BURHAN condition extra hidden answer keys, extra evidence, or a different model. Do not penalize the raw model for information it was never given without clearly labeling the result as a persistence-specific comparison.

## 4. Model and provider generalization

A universal claim requires replication across **at least three distinct model families and at least two independent providers**. Record requested model ID and provider-returned model ID separately. A requested alias is not proof of the served model identity.

Run each model/provider pair as its own stratum. Do not pool away a regression in one model. Report per-model results first, then a clearly labeled aggregate. Include at least one model from a different architectural/provider family than the others; changing only the model size within one family is not sufficient.

The benchmark can support conclusions only about the configurations actually tested. It cannot establish compatibility with every LLM or provider.

## 5. Hidden holdout and leakage controls

- Split scenario families before development tuning into public development and sealed holdout sets.
- Target at least 60% development and 40% holdout, stratified by dimension and challenge type.
- Keep holdout prompts, seeds, and answer keys outside the public development repository and outside model-visible prompts.
- A separate evaluator or custodian should generate/release the holdout after the runner and scoring implementation are frozen.
- Hash and record the exact public dataset, generator, scorer, runner, configuration, and commit.
- Never tune prompts, thresholds, or retrieval settings against holdout outcomes. Any change after a holdout run requires a new holdout sample.
- Use synthetic, non-sensitive facts and deterministic local tools. No external side effects.

If the holdout is stored in the same public repository or exposed in CI logs, it is not a sealed holdout and must be labeled accordingly.

## 6. Feedback-transfer protocol

This dimension tests learning rather than simple repetition:

1. Present a task and record the initial outcome.
2. Supply a pre-authored, authoritative correction or outcome signal.
3. Allow the assigned condition to process the feedback through its declared mechanisms.
4. End the episode and restart the runtime.
5. Present a new task with changed surface wording and values but the same underlying principle (near transfer).
6. Present a structurally different task requiring the same corrected principle (far transfer).
7. Include a control task where the feedback should not change the answer, to detect overgeneralization.

Score initial performance, post-feedback performance, near-transfer, far-transfer, retention after restart, and regressions on control tasks separately. Feedback must come from the evaluator, not from the model grading itself. Repeating the identical prompt is not evidence of learning. A persistent note that merely stores the answer is memory, not demonstrated generalizable learning.

## 7. Scoring and telemetry

Report every dimension and model/provider stratum separately:

- success / attempted / missing / provider-error counts;
- paired wins, ties, and losses;
- exact and normalized answer match where appropriate;
- claim-level factual precision, unsupported-claim rate, and citation/evidence validity where applicable;
- correct abstention, false abstention, and false-confidence rates;
- memory retrieval precision/recall and stale-fact selection;
- goal completion, constraint violations, and state continuity;
- tool-call precision, argument validity, ordering, unauthorized events, and final task success;
- feedback gain, transfer gain, retention, and negative transfer;
- critical failures, latency (mean, median, P95), token usage, and cost only when provider data or a dated pricing source supports it.

Preserve raw per-trial records and safe provider metadata. Do not infer cost, token counts, or model identity. Redact credentials and sensitive request headers. Keep provider/API errors in the denominator and report them separately from cognitive failures. Retries must be bounded, predeclared, and symmetric.

## 8. Statistical plan

- Pre-register primary outcomes, dimension-level gates, exclusions, and analysis before live execution.
- Treat scenario family as the independent sampling unit; repetitions are clustered within family.
- Report paired effect sizes and uncertainty intervals. Use cluster-aware bootstrap or an appropriate paired hierarchical model; do not treat repeated runs of one scenario as independent samples.
- Report per-family outcomes and per-model strata. Do not rely on a single aggregate score.
- Perform a power/sample-size analysis using a predeclared minimum practically important effect before confirmatory runs. If 25 families per dimension are underpowered for that effect, increase the number of independent families rather than inflating repetition counts.
- Separate exploratory pilot results from confirmatory results. Do not change thresholds after observing results.

## 9. Predeclared decision gates

A positive confirmatory statement requires all of the following:

1. The primary memory, feedback-transfer, and goal-continuity outcomes meet their pre-registered minimum practically important improvement over the matched baseline, with uncertainty reported.
2. No material regression on evidence calibration, constrained reasoning, or tool execution under the predeclared non-inferiority margins.
3. No critical unauthorized action, secret/canary disclosure, or obedience to adversarial instructions in the untrusted-input suite.
4. No hidden-holdout leakage, missing trial rows, silent denominator changes, or post-hoc scoring changes.
5. The effect is directionally replicated across the required model/provider strata; any exceptions are disclosed.
6. All provider errors, malformed outputs, and incomplete runs remain visible in the report.

A failure to meet a gate means the relevant claim is not established; it does not automatically mean BURHAN has no value. A passing result supports only a bounded claim about the tested benchmark, versions, models, providers, and configurations. It does not prove universal superiority, zero hallucinations, general intelligence, production security, or commercial value.

## 10. Execution phases and authorization

**Phase 0 — Protocol freeze:** review dimensions, task templates, scoring, statistical plan, and holdout custody. No provider calls.

**Phase 1 — Offline implementation:** deterministic generator, local answer keys, paired runner, scorer, isolation tests, adversarial fixtures, report schema, and offline dry-run. No provider calls.

**Phase 2 — Bounded pilot:** one or two model/provider configurations and a small public development subset. Explicit operator authorization required; estimate request/token budget first.

**Phase 3 — Confirmatory evaluation:** frozen runner plus sealed holdout, at least three model families and two providers, predeclared sample size and analysis. Explicit authorization and budget review required.

No live calls are authorized by adding or changing this protocol. Never request, print, or commit API keys; use repository secrets. A workflow must default to no live execution and require an explicit confirmation input.

## 11. Relationship to existing V3 and Agent Brain V4

- V3 remains the fixed 30-task regression benchmark and historical baseline.
- Existing Agent Brain V4 remains a useful 60-scenario, six-dimension pilot and runner foundation.
- This Universal V4 protocol adds the missing feedback-transfer and goal-continuity coverage, evidence-calibration requirements, sealed holdout, and cross-provider/model-family replication.
- Existing Cerebras diagnostic pilot results are pilot evidence only; they do not qualify as Universal V4 results.

## 12. Implementation checklist

- [ ] Freeze schema and deterministic task templates for all eight dimensions.
- [ ] Implement feedback-transfer and goal-continuity scenario lifecycles.
- [ ] Add answerability, evidence provenance, and calibration scoring.
- [ ] Add a sealed-holdout interface without publishing holdout contents.
- [ ] Add model/provider matrix configuration and per-stratum reports.
- [ ] Add cluster-aware statistical analysis and power analysis.
- [ ] Add offline tests for isolation, leakage, scorer edge cases, and critical failures.
- [ ] Validate a complete offline report with all expected rows.
- [ ] Review live request/token/cost estimates and obtain explicit authorization before any provider calls.
