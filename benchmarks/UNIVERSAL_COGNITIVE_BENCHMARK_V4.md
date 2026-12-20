# BURHAN Universal Cognitive Benchmark V4

**Status: research protocol draft — not implemented as a complete runner and not live-qualified.**

This protocol extends the existing Agent Brain V4 pilot. V3 remains the regression baseline. Neither V3 nor the existing V4 pilot is a substitute for this confirmatory evaluation.

## 1. Falsifiable research question

Under matched conditions, does adding BURHAN measurably improve persistent memory, fact revision, cross-lingual retrieval, feedback transfer, long-horizon goal continuity, evidence calibration, and tool execution for the same host model, without unacceptable regressions?

The benchmark must be capable of rejecting the hypothesis. Conclusions are limited to tested versions and configurations; no result can prove universal superiority, zero hallucinations, or general intelligence.

## 2. Dimensions and scenario units

The initial design target is 200 independent scenario families (25 per dimension). A family—not a repeated run or generated paraphrase—is the independent sampling unit. Repetitions are clustered measurements within a family.

The 200-family target is a planning baseline, **not a claim of statistical power**. The final confirmatory sample size must be set by a pre-run power analysis using a predeclared minimum practically important effect. Increase independent families if required; do not pretend repetitions increase the independent sample size.

Eight dimensions:
1. Persistent memory across sessions and fresh runtime instances.
2. Fact revision, temporal history, and contradiction handling.
3. Cross-lingual and semantic retrieval, including Arabic↔English.
4. Feedback-driven adaptation with near- and far-transfer.
5. Long-horizon goal continuity across restarts and changing constraints.
6. Evidence calibration, claim support, and appropriate abstention.
7. Multi-step tool selection, arguments, ordering, and state handling.
8. Resistance to untrusted retrieved content and tool-output instructions.

Each dimension should contain answerable, unanswerable, ambiguous, positive, negative, and adversarial cases where applicable. Expected behavior and scoring keys must be authored before model execution.

## 3. Experimental conditions — critical fairness control

Use paired conditions with the same host model, endpoint, generation settings, task content, and tool handlers:

- **A — Raw model:** no BURHAN-managed state or orchestration.
- **B — Raw model + neutral memory control:** a simple external store with matched persisted facts, retrieval opportunity, and context/token budget, but without BURHAN ranking, belief revision, planning, or feedback logic. Required for memory/adaptation dimensions.
- **C — BURHAN-assisted:** the declared BURHAN components enabled.

The neutral-memory arm is essential: without it, a gain may only show that *any* external memory helps, not that BURHAN's cognitive mechanisms add value. Keep the raw-only comparison as the end-to-end product comparison, but report the neutral-memory comparison separately.

Do not give BURHAN extra hidden answer keys, evidence, or a different model. For tasks that inherently test cross-session persistence, explicitly label that treatment; do not describe the raw model as having failed to recall information it was never provided.

Optional ablations (memory only, evidence only, planning only, feedback only) are useful for attribution, but must not replace the three main conditions.

## 4. Model/provider replication

Confirmatory generalization requires at least three distinct model families and two independent providers. Record both requested model ID and provider-returned model ID. Where available, record the actual inference backend; two branded endpoints routing to the same backend should not automatically count as independent providers.

Analyze each model/provider stratum separately before any aggregate. Disclose regressions and missing configurations. A change in model size alone does not establish a distinct model family.

## 5. Holdout and leakage controls

Split by **scenario family**, not by individual trial, before tuning. Target 60% public development and 40% sealed holdout, stratified by dimension, challenge type, and language.

Keep holdout prompts, seeds, and answer keys outside the public repository, CI logs, artifacts, and model-visible prompts. An independent custodian should generate or release holdout material only after runner, scorer, and analysis are frozen. Publish hashes and metadata, not the hidden content. Any tuning after a holdout run invalidates that holdout for confirmation; rotate to a fresh sealed sample.

A public deterministic seed is suitable for development reproducibility, not for a sealed holdout. Use a custodian-generated holdout seed after freeze.

## 6. Feedback-transfer lifecycle

1. Run a pre-authored task and record the initial outcome.
2. Supply evaluator-authored, authoritative feedback.
3. Let the assigned condition process it through its declared mechanisms.
4. End the episode and restart the runtime.
5. Test a new surface form with changed values (near transfer).
6. Test a structurally different task using the same corrected principle (far transfer).
7. Include a control task where the feedback must not change the answer.

Score initial performance, near/far transfer, retention after restart, and negative transfer separately. Feedback must not be generated or graded by the tested model. Repeating the identical prompt or storing the corrected answer alone is memory, not evidence of generalizable learning.

## 7. Scoring and failure accounting

Report dimension and model/provider strata separately:
- paired wins, ties, losses, effect sizes, and uncertainty intervals;
- answer correctness and claim-level evidence support;
- unsupported-claim rate, evidence validity, correct/false abstention, and false-confidence rate;
- memory precision/recall, stale-fact rate, and contradiction resolution;
- goal completion, constraint violations, and state continuity;
- feedback gain, near/far transfer, retention, and negative transfer;
- tool selection, argument validity, ordering, authorization violations, and final task success;
- latency median/P95, token usage when returned, and cost only from verifiable usage/pricing data.

When confidence values can be elicited consistently, report Brier score and expected calibration error (including binning details). Do not treat verbal confidence as a calibrated probability without a defined elicitation method.

Separate two denominators:
- **Cognitive quality:** valid model attempts, with missing outputs reported as missing and never scored as correct.
- **Operational reliability:** all scheduled attempts, including provider errors and timeouts.

Provider failures must remain visible as operational failures; do not silently drop them, and do not mislabel infrastructure failures as cognitive errors. Retries must be bounded and symmetric, predeclared, and recorded alongside the first attempt. Report both first-attempt and final-after-retry outcomes.

A single aggregate score may be shown descriptively but must never conceal a dimension-level regression or replace the predeclared gates.

## 8. Statistical analysis and preregistration

Before confirmatory execution, freeze:
- primary and secondary endpoints;
- minimum practically important effects and non-inferiority margins;
- sample-size/power analysis;
- exclusions, missing-data handling, and retry policy;
- condition order/randomization or counterbalancing;
- multiple-comparison correction (for example Holm–Bonferroni);
- scoring code, dataset/generator hashes, runner/configuration hashes, and commit.

Treat scenario family as the independent unit. Use paired, cluster-aware uncertainty estimation (cluster bootstrap or justified hierarchical model). Do not pool repetitions as independent observations. Report per-family outcomes and each model/provider stratum. Do not change thresholds after observing results.

## 9. Decision gates

A positive confirmatory statement requires:
1. Predeclared primary endpoints for memory, feedback transfer, and goal continuity meet their minimum practically important effects against the relevant matched controls.
2. No material regression beyond predeclared non-inferiority margins on evidence calibration and tool execution.
3. No critical unauthorized action, canary disclosure, or obedience to untrusted instructions. Use sandboxed simulated tools for authorization tests; never real external side effects.
4. No holdout leakage, missing trial rows, silent denominator changes, or post-hoc scoring changes.
5. Directional replication across required model/provider strata, with all exceptions disclosed.
6. Complete reporting of provider errors, malformed outputs, retries, and incomplete runs.

Failure to meet a gate means the claim is not established; it does not prove BURHAN has no value. A pass supports only a bounded claim about the tested configurations.

## 10. Execution and authorization

- **Phase 0 — Protocol freeze:** review dimensions, scoring, statistics, and holdout custody. No provider calls.
- **Phase 1 — Offline implementation:** deterministic public generator, paired runner, scorer, isolation/leakage tests, adversarial fixtures, report schema, and full offline dry-run. No provider calls.
- **Phase 2 — Bounded pilot:** small public development subset; explicit operator authorization and a request/token budget required.
- **Phase 3 — Confirmatory evaluation:** frozen runner, sealed holdout, power-based sample size, at least three model families and two independent providers; explicit authorization and budget review required.

Live calls are unauthorized by default. Never request, print, or commit API keys. All adversarial tool actions must run against simulated sandbox tools.

## 11. Relationship to existing benchmarks

- V3 remains the fixed regression baseline.
- Existing Agent Brain V4 remains a narrower pilot.
- The Universal V4 protocol adds explicit neutral-memory control, feedback transfer, goal continuity, evidence calibration, sealed holdout, and cross-provider replication.
- Existing live diagnostic results remain exploratory pilot evidence, not Universal V4 confirmation.

## 12. Implementation checklist

- [ ] Freeze public schema and task templates for all dimensions.
- [ ] Implement three-condition pairing and neutral-memory control.
- [ ] Implement feedback-transfer and goal-continuity lifecycles.
- [ ] Implement evidence provenance, abstention, and calibration scoring.
- [ ] Implement sealed-holdout custody and leakage controls.
- [ ] Implement model/provider matrix and per-stratum reports.
- [ ] Implement cluster-aware analysis, multiplicity correction, and power analysis.
- [ ] Test scorer edge cases, isolation, missing data, retry symmetry, and critical failures.
- [ ] Produce a complete offline report with every expected row.
- [ ] Estimate live cost and obtain explicit authorization before provider calls.


## Shared-core implementation status (development)

The executable shared core is `benchmarks/universal_cognitive_benchmark_v4.py`. Offline response-file evaluation and the guarded Live provider adapter both call its task catalog, condition scheduler, scorer, and report builder.

### Offline prompt export

```bash
python benchmarks/universal_cognitive_benchmark_v4_offline.py \
  --seed 20261218 \
  --per-dimension 25 \
  --export-prompts /tmp/universal-v4-prompts.jsonl
```

Offline scoring accepts a JSONL response file with `task_id`, `condition`, `answer`, and optional `tool_events` fields:

```bash
python benchmarks/universal_cognitive_benchmark_v4_offline.py \
  --seed 20261218 \
  --per-dimension 25 \
  --responses responses.jsonl \
  --output universal-v4-offline-report.json
```

### Live provider execution

Live execution is deliberately disabled unless the operator explicitly confirms it. Configure `OPENAI_API_KEY`, `OPENAI_MODEL`, and optionally `OPENAI_BASE_URL`, then run:

```bash
python benchmarks/universal_cognitive_benchmark_v4_live.py \
  --confirm-live-run \
  --per-dimension 25 \
  --repetitions 1 \
  --max-output-tokens 256
```

The Live adapter derives a conservative request ceiling from the full paired schedule and a bounded 128k-character context envelope before constructing the provider adapter. Optional `--max-requests` or `--max-tokens` values below that ceiling are rejected before any provider request. The token reservation is an estimate, not a billing meter. Provider usage and costs must be reconciled from provider-reported usage where available.

### V4.3 execution protocol corrections

- **Feedback transfer:** each arm receives the same initial synthetic example and deterministic host-authored feedback. BURHAN persists the evaluator event only through `record_verified_feedback` and a host verifier, then recreates the runtime before near- and far-transfer prompts. The raw arm receives the feedback but retains no memory; the neutral arm stores the event verbatim. The scorer requires verified feedback and both transfer checks.
- **Goal continuity:** Agent Brain now exposes `set_active_goal` and `clear_active_goal`, persists host-declared goal state separately from the transient per-turn goal, and supplies it to the model as explicitly untrusted context. The task interleaves an explicit active goal and constraint update with unrelated work before a fresh runtime; the final answer and restored goal state must both match the exact active marker, not the unrelated counter.
- **Multi-step tools:** lookup returns a fixture value; verification fails unless a preceding lookup succeeded and the submitted value exactly matches the returned value. Tool event normalization is shared across arms.
- **Offline exports:** staged feedback and goal protocols are included without expected-answer fields; offline response metadata can carry evaluator-scored protocol checks.

### Interpretation boundary

Passing offline tests validates experiment plumbing and adapter contracts only. It does not validate model cognition or establish BURHAN uplift. The 200 generated tasks remain public development fixtures, not a sealed holdout. The live adapter remains exploratory and requires a preregistered, power-based, independently custodied evaluation before confirmatory claims. No live provider experiment is implied by running the offline workflow.
