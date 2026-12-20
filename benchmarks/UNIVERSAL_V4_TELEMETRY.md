# Universal V4 provider telemetry

The instrumented entry point is `python -m benchmarks.universal_cognitive_benchmark_v4_instrumented_live`.
It reuses the existing shared task plan, three conditions, scoring logic, live
executor, and hard budget guard. It adds per-trial records for every provider
call observed by the wrapped adapter.

Each call record contains:
- task, family, dimension, condition, execution seed;
- an explicitly coarse `trial_execution_unclassified` stage label;
- serialized prompt byte count, a conservative character/byte-derived token estimate,
  and SHA-256 of the prompt (not the prompt text);
- latency, requested model ID, and provider-returned model ID only when exposed;
- provider-reported usage only when exposed by the adapter response/history;
- provider error type when the call raises.

Prompt text, API keys, and other credentials are not copied into telemetry records.
A missing returned model ID or usage object remains missing; the runner does not
substitute the requested model or an estimate as provider telemetry.

The runner attaches each trial's call records and aggregate counts to that trial's
scored row, including calls made before a trial-level operational exception.
The global hard request/token reservation remains in force. The reservation is
not billing telemetry.

## Known limitation

The current wrapper cannot distinguish setup, scored, tool-cycle, feedback,
near-transfer, and far-transfer calls inside the existing executor. It labels
these calls `trial_execution_unclassified` deliberately. Therefore this commit
improves per-trial call accounting, context size estimates, latency, and optional
provider metadata, but **does not complete stage-level provenance**. A later
executor refactor must explicitly set stage context around each lifecycle phase.

This is an exploratory instrumentation path, not a confirmatory benchmark.
It makes no provider calls on import. Actual Live execution still requires
`--confirm-live-run`, credentials, and a budget that covers the complete paired plan.
