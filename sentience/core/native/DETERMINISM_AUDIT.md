# Native determinism audit: FlatCoordMap::for_each

Audit scope: all `for_each` / `for_each_mut` calls in
`sentience/core/native/src/sentience_core.cpp` on
`fix/cache-tiebreak-for-each-audit`.

| Source line (at audit time) | Use | Order sensitivity | Action |
|---|---|---|---|
| 322 | Gather belief cells for consolidation ranking | Callback order only populates a vector; `nth_element` uses score descending then packed key ascending | Deterministic total order |
| 861 | Count known cells in a local radius | Integer count; commutative | No ordering dependency |
| 898 | Detect whether any known cache exists | Boolean OR; commutative | No ordering dependency |
| 1076 | Select nearest cache target | Equal-distance winner previously depended on map traversal | Fixed: distance ascending, then packed coordinate key ascending |
| 1213 | Serialize belief cells | Serialized byte order previously depended on map layout | Fixed: collect and sort by packed coordinate key before writing |

## Cache tie-break

The selector is now explicit:
1. Shorter Manhattan distance wins.
2. For equal distances, smaller packed coordinate key wins.

The test feeds the same tied candidates in forward and reverse order and requires identical selected coordinates.

## Serialization order

The state format and cell payload are unchanged. Only the order of cell records is canonicalized by packed coordinate key. A regression test creates equivalent belief states from opposite observation orders and compares serialized bytes.

## Scope and limitations

This audit covers the five current call sites in `sentience_core.cpp`; it is not a proof about unrelated translation units or future call sites. Any new `FlatCoordMap::for_each` use that affects a choice, ranking, serialized representation, or externally visible output must define its ordering semantics explicitly.
