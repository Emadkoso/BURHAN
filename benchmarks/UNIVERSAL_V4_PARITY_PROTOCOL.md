# Universal V4 parity and attribution protocol

## Control conditions

- `raw_model`: setup facts are replayed as ordinary prior-context text in the scored request. This is the stateless-provider equivalent of an ordinary conversation transcript.
- `raw_model_with_neutral_memory_control`: the same facts are written to and read from the executor's neutral external store, then serialized into the scored request.
- `burhan_assisted`: BURHAN receives the setup through its runtime and uses its persisted state after runtime recreation.

The raw and neutral controls use the exact same model-visible context prefix and fact ordering. For feedback-transfer trials, both receive the same host-verified feedback payload and setup facts. A regression test compares their serialized request messages byte-for-byte. This prevents prompt wording or fact-content differences from masquerading as a memory-system effect.

The neutral store is intentionally non-semantic and non-generative: it stores the evaluator-provided strings verbatim, keyed by task ID, and returns those same strings. It does not summarize, rank, embed, infer, or add facts. This is a transparent external-memory control, not a second cognitive agent.

## Call and token attribution

Each provider call records task ID, family, dimension, condition, stage, requested model, prompt byte count, SHA-256 prompt fingerprint, estimated prompt tokens, latency, and provider-reported usage/model identity when the adapter exposes them. No prompt text or credentials are stored in telemetry. Per-trial summaries are attached to scored rows; the report includes total calls by condition and stage plus the per-call records.

The byte/3 token estimate is a conservative instrumentation proxy, not tokenizer-exact usage and not a billing amount. Provider-reported usage is authoritative when present. Missing provider usage must remain explicitly missing; do not substitute the estimate and label it actual usage.

## What is and is not matched

The two non-BURHAN controls have byte-identical model-visible context for the same trial. Setup facts, evaluator feedback, task prompt, and fact order are matched. The BURHAN arm is not forced to use the same internal prompt or number of calls because those are part of the treatment being evaluated. Instead, its complete call count, stage attribution, prompt-size proxy, latency, and any provider usage are reported so resource differences are visible.

Therefore, this protocol supports a controlled comparison with measured resource accounting; it does not claim exact total-token parity across the BURHAN and raw-model arms. Analyses must report accuracy together with calls and token usage, and must not interpret a raw accuracy difference without discussing exposure and resource differences.

## Evidence boundary

Offline fixture tests validate serialization, attribution, and schedule wiring only. They do not establish model quality. A causal performance claim requires a completed live paired run, valid attempts in all conditions, provider identity and usage where available, and analysis of paired outcomes alongside resource consumption.
