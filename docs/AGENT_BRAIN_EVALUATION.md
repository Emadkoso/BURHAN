# Agent Brain evaluation policy

This document defines how to interpret the offline and live Agent Brain evaluations. Live workflows are diagnostic and are not pull-request merge gates.

## Offline CI and NPC Brain

- NPC Brain's deterministic decision path does not require a hosted LLM or inference API.
- "Offline" describes the runtime/inference path; GitHub Actions may still download dependencies and actions during CI.
- Agent Brain offline tests use deterministic local model stubs/mocks to verify middleware behavior: memory persistence and retrieval, tool policy, budgets, and execution handling. They do not establish language-model reasoning quality or live-model uplift.

## Paired Agent Brain vs Raw Model evaluation

- Both conditions in a trial use the same configured endpoint, exact model identifier, and shared model callable. There is no provider fallback within this paired run.
- Each condition row records `provider_used` and `model_used`; both JSON and CSV preserve this attribution.
- A pair is valid only when `provider_used_sentience == provider_used_raw` and `model_used_sentience == model_used_raw`. Mismatched pairs are excluded from paired deltas.
- Results from different model identifiers, provider endpoints, or runs are separate experiments. Do not combine their recall or success rates as if they were one model.
- The scheduled paired workflow uses one exact OpenRouter model ID for both arms. The manual workflow requires an exact model slug.

## Semantic-memory live diagnostic

- Its provider chain is a run-level preflight fallback: it selects one provider before query evaluation and pins it for every verifier request. A request failure after evaluation begins aborts the run; it never switches provider mid-run.
- HTTP 401, 402, 403, and 422 are permanent preflight failures (fail-fast). A 429 is fallback-eligible only when the response contains an explicit rate-limit or quota marker. Transient 5xx/network failures may fall back during preflight.
- `PASS`: the first configured provider passed preflight and the pinned evaluation completed.
- `DEGRADED`: a later preflight provider was selected and the pinned evaluation completed. Keep its provider/model report separate; do not pool it with another provider/model run.
- `FAIL`: no provider passed preflight, a permanent credential/permission/billing/input error occurred, or evaluation failed/incompletely completed. If no JSON report can be written, the workflow job conclusion is authoritative.
- The configured semantic diagnostic fallback chain currently uses different model identifiers. A fallback run is therefore diagnostic-only and must be marked `DEGRADED`; it is not evidence of one stable model's behavior or a controlled head-to-head comparison.

## Evidence limits

The semantic-memory dataset is previously inspected, not a blind holdout. Live evaluation is diagnostic evidence, not release certification. Provider-side prompt templates, decoding defaults, tokenization, and serving behavior may differ even when providers expose similarly named model families.
