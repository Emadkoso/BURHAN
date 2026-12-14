# Native determinism audit: FlatCoordMap iteration

Branch: `fix/cache-tiebreak-for-each-audit`.

## Repository-wide `for_each_mut` search status

The exact GitHub code-search query for `for_each_mut` returned zero indexed matches, but GitHub marked the result set incomplete. Therefore this is **not** treated as proof that the repository contains no calls. The native header declares the method; no call is visible in the reviewed native implementation. A complete checked-out recursive grep is still required before closing this audit item.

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
