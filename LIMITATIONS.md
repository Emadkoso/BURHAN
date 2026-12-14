# Limitations

## Native benchmark coverage

- The 64x64 benchmark does not exercise `BeliefStore::consolidate`: the diagnostic counters reported zero `consolidate_calls_entry` and zero `consolidate_cells_processed` in all 16 benchmark scenarios.
- This is a workload-coverage observation, not a failure and not proof that consolidation is unreachable in production. Memory-pressure workloads may exercise it.
- The translation-unit-wide floating-point contraction policy covers `consolidate` as well as `Navigator::cell_cost`, even though consolidation was not exercised by this benchmark.
- Do not replace the translation-unit-wide policy with a Homeostasis-only/function-scoped policy without first testing the memory-pressure path and rechecking cross-architecture parity.
