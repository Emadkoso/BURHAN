# Independent Memory Mechanism Benchmark v1

## Purpose

This is an external, reproducible comparison of BURHAN's existing
`FactLifecycleManager`/TII fact lifecycle against independent baselines.
It does not modify `burhan/` and does not use the previous FakeModel benchmark.

## Conditions

1. **BURHAN TII** — the public `FactLifecycleManager` API, followed by a TII
   snapshot save, process-object destruction, reload, and query.
2. **SQLite event store** — an independently implemented append-only reference
   store with explicit corrections, conflict rejection, and restart/reopen.
3. **Raw transcript** — append-only events with latest matching mention selected.
4. **BM25 + recency** — lexical retrieval with IDF and recency as an explicit
   tie-breaker; it does not receive lifecycle semantics.

All four systems receive the same structured event stream and query per case.
No system is given the expected answer at runtime.

## Dataset

160 deterministic cases, 40 per category:
- explicit correction;
- unconfirmed conflicting assertion;
- three sequential corrections;
- target retrieval with twelve unrelated entity/slot distractors.

The generator seed and SHA-256 of the serialized dataset are included in the
report. The generated corpus is synthetic and its seed is public; this is not a
hidden test set.

## Metrics

- active-value accuracy;
- exact superseded-history count;
- detection of unconfirmed conflicts;
- successful persistence/reopen for BURHAN and SQLite.

Each rate includes a 95% Wilson interval. Case-level actual and expected values
are included to permit independent audit.

## Run

`python -m pytest -q tests/test_independent_memory_benchmark_v1.py`

`python -m benchmarks.independent_v1.runner --json-out report.json`

The script uses only the Python standard library and the checked-out BURHAN
package. It makes no model, network, or paid API calls.

## Interpretation boundary

This benchmark evaluates a narrow memory mechanism. It does not measure
foundation-model reasoning, multilingual semantic generalization, source
authentication, prompt-injection resistance, long-horizon production behavior,
or general intelligence. A match with SQLite demonstrates mechanism parity,
not superiority. A claimed advantage must be supported by a separate,
pre-registered, independently authored held-out benchmark.
