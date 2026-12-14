# Limitations

## Native benchmark coverage

- The 64x64 benchmark does not exercise `BeliefStore::consolidate`: the diagnostic counters reported zero `consolidate_calls_entry` and zero `consolidate_cells_processed` in all 16 benchmark scenarios.
- This is a workload-coverage observation, not a failure and not proof that consolidation is unreachable in production. Memory-pressure workloads may exercise it.
- The translation-unit-wide floating-point contraction policy covers `consolidate` as well as `Navigator::cell_cost`, even though consolidation was not exercised by this benchmark.
- A dedicated `consolidate_stress.cpp` test now drives repeated 4,096-cell observations against a 128-cell belief-store cap and checks that the cap is enforced and the current goal is retained.
- The stress test passed on Linux x86_64 and ARM64 with both GCC and Clang: four rounds each, 4,096 inputs per round, 128 retained cells, and the current goal retained in every round.
- The macOS Apple Silicon execution of this stress test is still pending in Actions run `49396024998`; do not generalize the Linux result to Apple Silicon until that job passes.
- The translation-unit-wide policy addresses floating-point contraction only; it does not itself prove functional correctness of consolidation.
- Do not replace the translation-unit-wide policy with a Homeostasis-only/function-scoped policy without a passing memory-pressure test and rechecked cross-architecture parity.
