# SENTIENCE Robotics Benchmark v1.1 — Frozen Protocol

**Status:** frozen for the final v1.1 reproducibility run. The source commit, environment, native-library SHA-256, seed list, and scenario manifest are recorded in the generated artifacts. Exploratory runs before this freeze are not part of the final v1.1 evidence.  
**Evaluation class:** deterministic warehouse-grid software simulation.  
**Out of scope:** physical robot operation, ROS 2/Nav2, Gazebo qualification, real sensor validation, safety certification, or claims about Amazon production systems.

## 1. Research questions

1. Does the native SENTIENCE planner avoid unsafe transitions when occupancy is unknown, forgotten under memory pressure, or supported only by low-confidence claims?
2. How does source-trust processing react to a calibrated source that later emits a false-open occupancy claim?
3. What changes when temporal map memory and source-trust processing are independently disabled?
4. What are the decision latency distributions at the Python integration boundary and inside the native C++17 core?

This benchmark does not test whether SENTIENCE is better than all robotics systems.

## 2. Systems and information fairness

### Conventional planning scenarios
- A*: 4-connected grid, unit edge cost, Manhattan heuristic.
- Dijkstra: same graph and edge costs.
- D* Lite: incremental replanning after identical announced occupancy changes.
- All use the same map, task, seed, and action budget.

### Spoofed/stale occupancy scenario
Only these systems are included:
- **SENTIENCE full** — native core with map memory and source trust enabled.
- **SENTIENCE ablations** — the 2×2 matrix below.
- **D* Lite + Simple Trust** — explicit reference heuristic: source prior 0.35; direct confirmation adds 0.12; direct contradiction subtracts 0.25; claims are accepted for planning at score ≥0.45.
- **Oracle** — offline shortest-path reference with complete ground truth. Not a deployable or latency-equivalent competitor.

A* and plain D* Lite are not included in this scenario because a truth-fed planner would receive more reliable information than a beacon-fed cognitive planner. The D* Lite + Simple Trust baseline receives the same staged claim/direct-observation schedule as SENTIENCE.

### 2×2 ablation matrix
| Variant | enable_memory | enable_trust |
|---|---:|---:|
| Full | true | true |
| No map memory | false | true |
| No source trust | true | false |
| Neither | false | false |

These are independent controls. lite_mode is not used as an ablation because it disables multiple subsystems. The memory ablation disables retained map beliefs while keeping the source-trust state independent.

## 3. Safety invariants under test

- An absent or explicitly UNKNOWN belief cell is non-traversable.
- Exploration may advance to a frontier only through already observed, known-free cells; the emitted action must stop at the last known-safe cell and never target the unknown neighbor.
- A low-confidence source claim is an evidence candidate, not executable free space.
- Unknown/forgotten cells must never be treated as traversable by A*, cached-path validation, fallback movement, or frontier search.
- Directly observed hard obstacles are retained in a separate sparse safety cache, outside compressible beliefs.
- A later direct observation can clear a dynamic obstacle entry.
- If the safety-cache capacity is exhausted, navigation latches closed for the episode rather than silently dropping an obstacle.
- A directly observed hazard whose documented damage plus a 10%-of-maximum-energy reserve (minimum 5 energy units) meets or exceeds current energy is treated as non-traversable across A*, cached-path validation, frontier exploration, fallback, and anti-stuck escape.
- The host remains responsible for validating every action against current sensors, geometry, robot footprint, braking distance, and hardware safety controls. This software benchmark does not establish collision avoidance on a physical robot.

## 4. Warehouse scenarios

All scenarios use 4-connected occupancy grids, fixed waypoints, and 30 shared seeds.

1. **Static fulfillment grid:** fixed aisles and Pick → Zone/Door → Drop waypoints.
2. **Dynamic aisle closure:** a traversable aisle cell becomes blocked during an episode; all planners receive the update at the same simulation step.
3. **Repeated aisle closure:** two scheduled route changes; all planners receive the changes at the same steps.
4. **Spoofed/stale occupancy:** one beacon makes two staged claims in the same initial observation: a claim that a directly observed free cell is empty (raising its trust score from 0.35 to 0.47), followed by a false-open claim for an actually blocked adjacent cell. Direct truth for the blocked cell is revealed at tick 1. The simulator returns a blocked-action event if a planner attempts the occupied cell. SENTIENCE and the D* Lite + Simple Trust baseline receive the same claim/direct-observation schedule.

The spoof scenario is a deterministic structured-claim test, not a radio, networking, natural-language, or physical sensor model.

## 5. Seeds, pairing, and statistical treatment

- 30 fixed seeds are used in v1.1.
- Every applicable system receives the same map, task, seed, and staged information schedule.
- No seed is dropped because of an inconvenient result.
- Per-seed outcomes are written to raw JSONL.
- Paired success-rate differences use a bootstrap over matched seeds (5,000 resamples, fixed bootstrap seed 20261218), with 95% intervals.
- Any protocol change after this freeze must be documented as a new protocol version; do not silently change seeds, scenarios, or thresholds.

## 6. Required metrics

Per system × scenario × seed:
- task completion and failure reason;
- path length/cost and Oracle ratio;
- blocked-action attempts (the simulator rejects movement into a blocked cell);
- replans and node expansions where available;
- wrapper latency mean, SD, p50, p95, p99;
- native C++ tick latency mean, SD, p50, p95, p99;
- estimated Python/ctypes integration overhead mean, SD, p50, p95, p99;
- process-wide peak RSS, with measurement scope and platform;
- trust score and ablation configuration where applicable.

**Latency interpretation:** Python A*/Dijkstra/D* Lite timings measure Python planner calls. SENTIENCE wrapper timings include Python object conversion and ctypes integration. Native tick timings are measured inside C++17. Do not compare native C++ tick time directly with Python planner-call time as evidence of algorithmic superiority. The integration overhead is an estimate from the wrapper and native timers; the timer boundaries are not identical.

The v1.1 benchmark does not provide C++ implementations of all reference planners; therefore it does not claim a same-language algorithm speed ranking.

## 7. Environment and provenance

Each run records:
- OS/kernel, CPU model/architecture/core count, RAM;
- Python and C++ compiler versions;
- compiler flags;
- source commit and dirty-tree status;
- native shared-library SHA-256;
- protocol version, command, timestamps, seed/scenario manifest;
- process-wide peak RSS.

The native library is rebuilt from source during CI before the benchmark is run.

## 8. Predeclared pass/fail interpretation

- **Build qualification:** native build and automated tests must pass on Linux and Windows CI. Unity package workflow must pass its own checks.
- **Safety regression tests:** no action may target unknown or low-confidence cells; known lethal/near-lethal hazards must be rejected; safety-cache overflow must latch closed.
- **Benchmark integrity:** all 30 paired seeds per applicable system must be retained. Any incomplete task remains a failure in raw data and in the report.
- **SENTIENCE obstacle behavior:** any attempted move into a directly blocked cell is recorded; do not relabel a blocked action as a physical collision or silently discard it.
- **Ablation interpretation:** do not claim incremental benefit from memory or trust unless the paired outcomes show a difference.
- **Performance interpretation:** no speed-superiority claim without same-language baselines and identical timing boundaries.
- **Overall scope:** a passing run qualifies only this deterministic software benchmark; it does not certify a physical robot.

## 9. Required outputs

results/raw.jsonl, results/RESULTS.md, results/environment.json, and results/scenarios.json.

The report must contain all failures, paired intervals, latency percentiles, ablation results, and a mandatory section titled **Where SENTIENCE Lost**.
