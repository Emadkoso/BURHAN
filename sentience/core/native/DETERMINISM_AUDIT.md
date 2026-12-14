# Native determinism audit: FlatCoordMap iteration

Branch: `fix/cache-tiebreak-for-each-audit`.

## Repository-wide `for_each_mut` search status

All 20 C/C++ source/header files in the repository tree were fetched and scanned for the exact token `for_each_mut`. The only match is the method declaration at `sentience/core/native/src/sentience_core.hpp:135`; there are **zero call sites** in those C/C++ files. GitHub's indexed code-search response was empty but marked incomplete, so this does not certify every non-C/C++ text file under `sentience/`, `tests/`, and `scripts/`. Because `FlatCoordMap` is a native C++ type, the relevant implementation-level call-site audit is complete; a literal all-file recursive grep remains an explicit documentation/text-file check, not a proven zero across every file type.

## Native `FlatCoordMap::for_each` call-site audit

Scope: the five call sites in `sentience/core/native/src/sentience_core.cpp`.

| Approx. source line | Use | Order sensitivity | Action |
|---|---|---|---|
| 322 | Gather belief cells for consolidation ranking | Callback order only fills a vector; `nth_element` uses score descending, then packed key ascending | Deterministic total order |
| 861 | Count known cells in a local radius | Integer count; commutative | No ordering dependency |
| 898 | Detect whether any known cache exists | Boolean OR; commutative | No ordering dependency |
| 1076 | Select nearest cache target | Equal-distance winner previously depended on map traversal | Fixed: distance ascending, then packed coordinate key ascending |
| 1213 | Serialize belief cells | Serialized byte order previously depended on map layout | Fixed: sort by packed coordinate key |

## Cache selection regression coverage

The test covers:
- Three equal-distance caches across all six insertion permutations.
- A mixed set with two tied nearest caches and one farther cache.
- Seven candidates (more than four), including multiple nearest ties, in forward and reverse order.

## Serialization version and compatibility

- `SENTIENCE_STATE_VERSION` is now `2`; new saves write canonical packed-key order.
- The deserializer continues to accept version `1` because the record layout and field payloads are unchanged.
- Loading a v1 save reconstructs the map; the next save writes v2 in canonical order.
- The regression test emulates a v1 header, loads it, and verifies the migrated v2 bytes equal the canonical current save.
- Adapter envelope versioning remains separate; the nested brain state carries its own version.

This is a compatible format evolution, not a breaking change to the field layout. Cross-platform replay equivalence still requires the pending Apple job and parity gate.

## Scope limitations

This audit does not claim that a repository-wide recursive grep has completed. The method declaration in the header and the incomplete GitHub code-search result are recorded explicitly. Do not close the `for_each_mut` gate until a complete source checkout/search has been run and its output reviewed.

## Cross-platform v1 migration test

The native `FlatCoordMap` is a custom open-addressing table with an explicit integer hash (`hash_u64`), linear probing, and direct table traversal. It does not use `std::unordered_map`; therefore a blanket claim that libstdc++ versus libc++ necessarily changes its traversal order is not established.

The new `state_migration_cross_platform.cpp` is compiled twice in CI: the fixture emitters use the actual pre-v2 serializer from commit `a0c50fb08ba67bd0783b0947e3c2fb8dbb1f770b`, while the verifier uses the current v2 serializer/loader. The x86_64 runner emits a v1 save from forward observation order; the ARM64 runner emits a v1 save from reverse observation order. CI requires the resulting v1 byte streams to differ, then loads both streams on both x86_64 and ARM64 and compares 16 decisions. The resulting fingerprints must also match between architectures.

This exercises the historical v1 writer and current v2 reader across architectures. The two fixture orders are deliberately varied to stress the old writer's actual hash-table traversal; they are not claimed to be archival saves recovered from previously deployed game builds.
