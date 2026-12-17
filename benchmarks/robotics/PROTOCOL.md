# SENTIENCE Robotics Benchmark v1 — Preregistered Protocol

**Protocol status:** design frozen before benchmark execution.  
**Version:** 1.0-draft  
**Evaluation class:** deterministic, offline warehouse-grid software simulation.  
**Not in scope:** physical robot operation, ROS 2/Nav2 integration, Gazebo qualification, real sensor validation, safety certification, or claims about Amazon's production systems.

## 1. Research question

Under identical warehouse-grid maps, task definitions, observation access, compute environment, and random seeds, how does the existing native SENTIENCE NPC core compare with conventional shortest-path planners and an information-equivalent cognitive baseline on task completion, path cost, replanning after map changes, collision/blocked-action outcomes, and decision latency?

The benchmark tests this bounded question only. It cannot establish that SENTIENCE is better than all robotics systems.

## 2. Systems and comparison fairness

### Tier A — conventional planners
- A*: fixed admissible Manhattan heuristic, 4-connected grid, unit edge cost.
- Dijkstra: same graph and edge costs as A*.
- D* Lite: incremental replanning on the same graph after explicitly announced edge/cell cost changes. The implementation must pass independent shortest-path consistency tests before inclusion.

### Tier B — cognitive comparison
- Native SENTIENCE core through the existing `sentience.native_bridge.NativeNPCBrain` wrapper.
- A* + bounded heuristic memory/trust baseline may be added only after its information inputs, update rules, memory budget, and trust rules are fully specified. It must not be described as equivalent until verified.

### Tier C — Oracle
- An offline shortest-path solver with access to the complete ground-truth map and all scheduled changes.
- Oracle is a lower-bound reference for path cost, not a deployable competitor and not a latency-equivalent system.
- For dynamic tasks, Oracle knows the complete change schedule. This advantage must be explicit.

All systems receive the same start, goal, traversability costs, map updates, task deadline, and action budget. If a system is given less information, that difference must be reported and not hidden in the headline comparison.

## 3. Warehouse scenarios

All maps use a 4-connected occupancy grid with explicit dimensions, corridor width, stations, and task endpoints. A task is Pick → Zone/Door → Drop, with each waypoint and transition recorded.

1. **Static fulfillment grid:** fixed aisles, shelves, cross-aisles, pick stations, and drop stations.
2. **Dynamic aisle closure:** a traversable corridor cell becomes blocked during an episode; each planner receives the update at the same simulation step.
3. **Misleading/stale beacon:** a structured false or stale sign claim is introduced and later contradicted by direct observation. This scenario is eligible only if the native interface path actually consumes the claim and the event schedule is identical for all comparable systems. No natural-language deception is implied.
4. **Repeated blockage / decision-budget stress:** repeated route invalidations and a fixed per-decision expansion/time budget. Deadline misses and planner budget exhaustion count as failures, not silently discarded samples.

The grid is an abstraction. It does not model continuous kinematics, localization drift, robot footprint, multi-robot traffic, lift/door hardware, or warehouse operational constraints.

## 4. Seeds, pairing, and sample size

- Use **30 fixed seeds** for the initial preregistered run; expand to 100 only as a separately versioned protocol amendment made before examining expanded results.
- Every planner receives the exact same seed/map/task/change schedule for a paired episode.
- Publish the seed list and generated scenario manifest.
- No seed may be dropped because it produces an inconvenient outcome. Invalid harness runs must be reported with a reason and rerun under the same seed.
- Report paired success-rate differences and 95% confidence intervals. The runner uses a paired bootstrap over seeds (5,000 resamples; fixed seed 20261218). This is not a substitute for a larger independent replication.
- Report all per-seed outcomes in raw data. Averages alone are insufficient.

## 5. Required metrics

For every system × scenario × seed:

- task success (completed all waypoints within the fixed action/deadline budget);
- path length and path cost;
- suboptimality ratio = system path cost / Oracle path cost, with unreachable/failed cases reported separately rather than assigned a misleading finite ratio;
- collision count and blocked-action count (the grid harness must distinguish an attempted move into an occupied cell from a physical collision);
- replans and expansions, where available;
- decision latency in milliseconds: mean, standard deviation, p50, p95, p99;
- process-wide peak resident set size (RSS), with measurement method and platform stated; this v1 runner does not attribute RSS to individual planners;
- timeout/budget exhaustion and invalid-output counts.

Latency boundary: A*/Dijkstra/D* Lite wall time measures the planner call; SENTIENCE wall time measures NativeNPCBrain.step including Python-to-ctypes marshaling, and native-reported tick time is recorded separately. These are not identical timing boundaries; do not use the wrapper-inclusive value as proof of native-core superiority. Exclude one-time build time from per-decision latency.

## 6. Environment and provenance

The executable v1 currently targets Linux/GCC because it requires the Linux shared-library path. Every run must record:
- OS name/version and kernel;
- CPU model, core count, and architecture;
- RAM;
- Python version;
- C++ compiler name/version and exact flags;
- source commit SHA and dirty-tree status;
- native shared-library SHA-256;
- benchmark protocol version;
- dependency versions;
- command line and start/end timestamps.

The native library must be built from the checked-out source during reproduction. A pre-existing binary is not accepted as proof of source-to-binary provenance.

## 7. Ablation study — eligibility rules

The intended comparisons are:
- full SENTIENCE;
- SENTIENCE with memory disabled;
- SENTIENCE with Beta Trust disabled.

However, these ablations are **blocked until independently controllable switches exist and are verified**. Current `lite_mode` disables multiple functions and therefore cannot be used as a memory-only or trust-only ablation. Removing sign claims from the input is a different-information control, not a Beta Trust ablation. Do not publish those substitutions under the requested ablation labels.

Before ablations are enabled, add isolated runtime switches, prove by unit tests that only the named subsystem changes, and record all other configuration values as identical.

## 8. Predeclared analysis and decision rules

- Primary outcome: paired task-success difference versus each eligible baseline.
- Secondary outcomes: Oracle-relative path cost, collision/blocked-action counts, decision latency, peak RSS, and replanning cost.
- A superiority statement requires a positive paired success difference with a 95% confidence interval excluding zero and no unacceptable regression in collision/blocked-action outcomes. Path-cost and latency superiority must be evaluated separately.
- If SENTIENCE loses on static maps or incurs higher latency/resource use, those results remain in the report.
- If the benchmark lacks an eligible baseline, valid ablation, or enough successful harness runs, state that the corresponding question remains unanswered.
- No aggregate score may conceal a critical failure category.

## 9. Mandatory report section: Where SENTIENCE Lost

The generated report must include:
- scenarios/seeds where SENTIENCE failed or was slower;
- static-map overhead versus A*/Dijkstra;
- path-cost gap to Oracle;
- budget exhaustion and blocked-action cases;
- memory and latency overhead;
- capabilities outside the grid abstraction that were not tested.

This section may not be deleted or manually rewritten to improve the narrative.

## 10. Safety and interpretation

This is a software-only, deterministic simulation. It does not validate robot hardware, continuous motion, braking distance, perception, localization, human interaction, safety-rated controls, or operational reliability. No generated command is to be sent to a physical robot. Any future hardware work requires a separate safety case, independent review, and supervised test plan.

## 11. Version 2 boundary

ROS 2, Nav2, Gazebo, TurtleBot3, continuous kinematics, and multi-agent path finding are deferred until v1 is implemented, reproduced, and reviewed. Their presence in a future roadmap must not be represented as current support.
