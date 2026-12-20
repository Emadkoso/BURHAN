# Universal V4 cross-condition parity audit

**Audit status:** static source review of the development Live adapter; not a live experiment.
**Reviewed ref:** `research/universal-cognitive-benchmark-v4`
**Scope:** the three-arm adapter and its budget/report contract.
**Decision:** do not treat the current adapter as confirmatory-ready. The offline CI success validates code contracts, not cross-arm causal comparability.

## Verified implementation facts

1. The scheduler pairs each task across `raw_model`, `raw_model_with_neutral_memory_control`, and `burhan_assisted`, and randomizes condition order within each task/repetition.
2. The raw and neutral arms send setup turns as separate adapter calls. The adapter interface receives a fresh message list per call; prior setup calls are not explicitly replayed in the raw arm's scored-turn request.
3. The neutral arm prepends its verbatim setup store (and, for feedback tasks, the serialized host feedback) to scored prompts.
4. The BURHAN arm executes setup turns through `UniversalAgentBrain`, persists state, and creates a fresh runtime before the scored turn. Feedback and goal tasks have additional lifecycle operations.
5. The global `GuardedProvider` counts requests and reserves an estimated input envelope plus configured output tokens. It does not currently emit per-row actual input/output token usage, provider-reported usage, or per-condition call counts in the result rows.
6. The report records the requested model and base URL in the top-level Live report. The adapter/report path shown does not record a provider-returned model identifier.
7. The neutral store is intentionally verbatim and does not match BURHAN's semantic retrieval, ranking, belief revision, or planning. This is a useful baseline but not a matched implementation of all cognitive mechanisms.

## Parity risks that remain open

### P1 — Effective information/context exposure
The three arms do not receive identical scored-turn context representations. The raw arm has no persisted setup context at the scored turn; the neutral arm receives verbatim setup text; BURHAN receives its persisted memory/goal state through its own prompt construction. This is partly the intended treatment, but the effective information content and token volume must be logged and compared before interpreting a BURHAN-vs-neutral difference.

### P2 — Model-call opportunity and orchestration overhead
The arms may make different numbers of model calls because BURHAN's runtime can perform internal planning/tool/model steps, while raw tool handling uses a separate loop. The current aggregate request guard protects the total ceiling but does not establish equal call opportunity or expose per-arm counts. Report both total system cost and per-task call counts; do not force equal calls if that would remove the treatment, but disclose the difference.

### P3 — Token accounting
The 128,000-character envelope is a conservative preflight reservation, not measured token usage. Runtime reservation is based on serialized UTF-8 bytes divided by three plus output cap. Neither value is provider billing telemetry. Collect provider-reported usage when available and preserve estimated values separately.

### P4 — Returned model identity
Record requested model ID and provider-returned model ID (and backend/fingerprint where exposed) for every call or response. If the provider does not expose it, mark it unavailable rather than copying the requested ID.

### P5 — Trial-level provenance
Each result row should identify stage (setup, scored, feedback, near-transfer, far-transfer, tool cycle), request count, estimated prompt bytes/tokens, returned usage, latency, and operational failure. Keep first attempts and retries distinct; the current Live CLI config disables retries, which is suitable for a simple pilot if stated in advance.

## Required changes before even a bounded Live pilot

- Add per-condition/per-task instrumentation for model calls, stage, prompt bytes, estimated tokens, returned usage, latency, requested model, and returned model identity.
- Add explicit treatment metadata describing which setup facts are present in each scored-turn context and how they are retrieved.
- Add tests proving that the instrumentation accounts for every provider call, including setup and feedback-transfer stages.
- Preserve the current three arms; report raw-vs-BURHAN as end-to-end product comparison and neutral-vs-BURHAN as mechanism comparison.
- Run an offline parity report and review the context/call/token distributions before any Live request.
- Freeze the runner, scorer, public development seed, and analysis plan. Keep confirmatory holdout content outside this repository under independent custody.

## Pilot boundary

A bounded public-development pilot is exploratory only. It must not be described as confirmatory, statistically powered, or evidence of general superiority. A confirmatory run still requires a power-based number of independent scenario families, sealed holdout, multiple model/provider strata, and preregistered decision thresholds.

**No provider calls were made during this audit.**
