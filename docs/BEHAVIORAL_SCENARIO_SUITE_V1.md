# SENTIENCE Core Behavioral Scenario Suite v1

## Registration and scope

This suite contains four independently specified native SENTIENCE behavior fixtures. Each fixture states an observable expected outcome before execution. The suite is a component/behavior regression suite; it is not the native checkpoint/restore decision replay gate.

| Scenario ID | Stimulus | Preregistered expected outcome |
|---|---|---|
| `conflicting-witnesses-v1` | Two sources make incompatible claims about one tile; direct observation resolves them. | False witness trust decreases, correct witness trust increases, and pending claims are resolved. |
| `partial-observation-v1` | NPC receives no visible cells and has no local belief map. | Local unknown ratio is 1.0 and homeostasis favors exploration. |
| `survival-goal-conflict-v1` | NPC has 30% energy, a known cache, and a distant active goal. | Cache is selected ahead of the active goal. |
| `stuck-recovery-v1` | NPC remains at one position for the stall threshold. | Stuck is detected, escape is activated, failed target is blacklisted during TTL, and blacklist expires. |

## Result contract

The machine-readable report preserves each scenario ID, observed values, expected values, pass/fail, suite counts, and cross-engine status. A suite PASS means all four explicit expected outcomes passed in the pinned SENTIENCE test environment.

## Strict limitations

- These are SENTIENCE-native component/behavior tests. They do not claim equivalent Thespis fixtures.
- `cross_engine_status=not_comparable` is intentional until an independently validated native mapping and expected outcomes exist for each Thespis scenario.
- These tests do not establish general deception accuracy, broad NPC intelligence, latency, memory, scalability, or superiority.
- They are not restore/continuation replay tests. The separate native decision replay gate remains responsible for checkpoint/restore determinism.
- The survival-vs-goal case verifies the documented subgoal precedence at the component boundary; it does not claim a complete game-level survival strategy.

## Next expansion gate

Before adding a scenario, preregister its fixture inputs, native semantics, expected outcomes, and exclusion rules. Only mark a cross-engine result comparable after both adapters execute equivalent scenario intent without silently dropping fields.
