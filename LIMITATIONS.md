# Limitations

## Native benchmark coverage

- The 64x64 benchmark does not exercise `BeliefStore::consolidate`: the diagnostic counters reported zero `consolidate_calls_entry` and zero `consolidate_cells_processed` in all 16 benchmark scenarios.
- This is a workload-coverage observation, not a failure and not proof that consolidation is unreachable in production. Memory-pressure workloads may exercise it.
- The translation-unit-wide floating-point contraction policy covers `consolidate` as well as `Navigator::cell_cost`, even though consolidation was not exercised by this benchmark.
- A dedicated `consolidate_stress.cpp` test now drives repeated 4,096-cell observations against a 128-cell belief-store cap and checks that the cap is enforced and the current goal is retained.
- The initial memory-pressure stress test passed on Linux x86_64 and ARM64 with GCC and Clang, and on macOS Apple Silicon with Apple Clang: four rounds, 4,096 inputs per round, bounded belief-store size, and the current goal retained.
- That initial test checked capacity and goal retention, but did not compare the complete retained-cell set or a cross-platform fingerprint.
- A stronger reference-selection test now checks every retained cell field against the top-ranked reference set and emits a deterministic per-round fingerprint. CI comparison of Apple Silicon against Linux ARM64 is pending after the latest test/workflow update.
- The translation-unit-wide policy addresses floating-point contraction only; it does not itself prove functional correctness of consolidation.
- Do not replace the translation-unit-wide policy with a Homeostasis-only/function-scoped policy without a passing memory-pressure test and rechecked cross-architecture parity.

## Cross-architecture parity investigation

- The earlier no-FP-contraction 64x64 benchmark showed Apple Silicon versus Linux ARM64 mismatches in all 16 cases, including both discrete and floating-point parity hashes. FMA absence alone therefore did not close the parity gate.
- Code inspection found that the A* heap comparator ordered nodes by `f` only. Equal-`f` nodes had no deterministic secondary order, allowing standard-library heap implementations to choose different expansion sequences.
- The candidate branch now uses a total ordering by `f`, then `g`, then packed coordinate key. This is a diagnostic candidate fix, not yet accepted.
- `BeliefStore::consolidate` now also uses a total ordering: retention score descending, then packed coordinate key ascending. The tied-score stress test verifies the exact retained set against this rule.
- The new 16-case parity runner currently produces identical hashes on Linux x86_64 and ARM64 with GCC and Clang. Apple Silicon parity is pending.
- Five-run performance data from the earlier benchmark indicates the full no-FP-contraction build has a preliminary Apple Silicon p99 regression: median across case medians +3.16%, with a worst case median +21.61% (2,000 NPC, full mode, energy 60). Linux x86_64 and ARM64 five-run case-median deltas were -0.89% and -0.85%, respectively.
- A second, separate push-triggered run completed the additional five Linux ARM64 repetitions. Across ten ARM64 repetitions, no-FP versus baseline decision-p99 median across case medians was -0.48%, worst case median +1.76%, and worst individual paired sample +6.52%. Frame-p99 median across case medians was -0.46%, worst case median +0.81%, with one individual outlier +11.01%. The exact tie-break candidate still requires its own performance measurement; Apple ten-run data is pending.
- A later ten-run ARM64 batch (five push + five pull-request executions on the same commit) produced decision-p99 median across case medians 0.00%, worst case median +0.82%, and one worst individual paired sample +13.20%. Frame-p99 median across case medians was -0.08%, worst case median +1.51%, with one individual outlier +23.78%. The outlier occurred in the same 200-NPC cached/energy-85 case in push repetition 5; the other nine paired decision-p99 deltas for that case ranged from -9.80% to +0.49%. Do not hide the outlier; distinguish per-case median acceptance from a strict maximum-individual threshold. Apple ten-run data is still pending.
- The reference-selection consolidation stress test verifies the complete retained set and all stored fields. The newer tied-score variant now passes on Linux x86_64 and ARM64 with both GCC and Clang, producing identical four-round fingerprints; its Apple Silicon run and formal artifact-based diff are pending.
