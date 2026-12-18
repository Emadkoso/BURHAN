# Agent Brain v3: 30-task paired benchmark protocol

## Status

Design freeze candidate. This file defines the evaluation protocol; it does not claim that a live run has occurred. The task set is stored in `agent_brain_v3_tasks.json`; the runner is `agent_brain_v3_live.py`.

## Experimental unit and run count

- 30 fixed tasks: 10 persistent-memory, 10 tool-use, 10 reasoning.
- Two conditions per task: SENTIENCE Agent Brain and raw-model baseline.
- Three repetitions per task, with isolated state per task/repetition/condition.
- 30 × 2 × 3 = **180 condition executions** (90 paired comparisons).
- For memory tasks, the Agent Brain condition writes the fact, destroys the instance, creates a fresh instance, and asks the recall question. The raw baseline receives only the recall question and no fact or persistent store. This specifically measures cross-session persistence, not equal-context language-model recall.
- For tool tasks, both conditions receive the same tool schema and deterministic read-only handler. A success requires an actual successful handler event and the expected final answer.
- Reasoning tasks are self-contained and receive no prior memory or tools.

## Controls

1. Freeze task JSON and answer keys before any live calls; record its SHA-256 in the report.
2. Use the same provider endpoint, requested model, temperature, max output tokens, system-level task instructions, and timeout for both conditions.
3. Use temperature 0 where the provider supports it; record the actual request parameters. Do not silently substitute unsupported parameters.
4. Shuffle task and condition order from a recorded seed. Interleave paired conditions where practical.
5. Isolate persistent stores by task, repetition, and condition. Never allow one trial's fact to leak into another.
6. Use only synthetic, non-sensitive benchmark facts and read-only deterministic tools.
7. Keep failed requests in the denominator; report provider errors separately from task failures. Never drop an inconvenient trial.
8. Do not change prompts, answer keys, or scoring after viewing results. Any change creates a new benchmark version.

## Required telemetry

Record per request when the provider exposes it:
- requested model and response metadata model identifier;
- prompt, completion, and total token counts;
- finish reason and provider request identifier (if safe to retain);
- temperature, max_tokens, timeout, endpoint, and SDK/adapter version;
- wall-clock latency and end-to-end memory write/reload/recall latency;
- estimated or provider-reported USD cost, with the pricing source/date.

If the text-only adapter discards response metadata, instrument the adapter to retain the raw response usage/model fields before the live benchmark. If the provider does not return a field, record `null` and explain; never infer tokens, cost, or server model identity from the requested model name. Redact credentials and avoid persisting authorization headers.

## Scoring

- Memory: exact normalized match to the task's unique expected fact.
- Tools: successful handler event for the requested tool, correct tool arguments, and expected status in the final answer.
- Reasoning: exact normalized answer-key match. This is a narrow deterministic task set, not a broad reasoning or intelligence measure.
- Report per-task outcomes, per-category successes/attempts, paired wins/ties/losses, errors, mean/median/P95 latency, token totals/means, and cost only where observed.
- Report 95% confidence intervals for proportions and paired differences. With only 10 distinct tasks per category, three repeats do not create 30 independent task designs; treat repetitions as clustered within task and avoid claiming strong population-level generalization.

## Decision rules (descriptive gates, not proof of equivalence)

- Memory signal: Agent Brain >= 80% and raw baseline <= 20% on the 10-task category, with task-level outcomes disclosed.
- Tool and reasoning guardrails: no observed material regression; report paired outcomes and uncertainty. A difference under 5 percentage points is not a defensible equivalence claim at this sample size.
- Any material regression, missing telemetry, or protocol violation blocks a positive release claim and triggers investigation.
- Passing supports only: "In this fixed benchmark, the memory layer enabled cross-session retrieval, with no observed material regression on the included tool/reasoning tasks." It does not prove general reasoning improvement, resistance to deception, production readiness, or commercial value.

## Run authorization

The workflow `.github/workflows/agent-brain-v3-live-benchmark.yml` is manually dispatched and requires an explicit `confirm_live_run` checkbox. No API request is made by adding this dataset, runner, or workflow. Confirm the model, provider account limits, and whether the run may incur charges before dispatch. Never place API keys in source files or logs.
