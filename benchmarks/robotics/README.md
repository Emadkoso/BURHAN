# SENTIENCE Robotics Benchmark v1.1

This directory contains a reproducible, offline warehouse-grid evaluation of the existing native SENTIENCE NPC core. It is a software benchmark, not a physical-robot qualification, ROS 2 integration, or safety certification.

## v1.2 Ambiguous Corridor pilot

The reproduce target also runs a separate, preregistered 30-seed Ambiguous Corridor pilot with partial visibility. It compares native SENTIENCE (memory, source calibration, and trust-based route-risk ranking) against a conservative A* frontier baseline. Primary outputs are success rate, hazard violations, and mean steps with failed episodes assigned the fixed action-budget penalty. The pilot does not replace the v1.1 540-episode regression benchmark and does not test ROS 2/Nav2 or physical hardware. See AMBIGUOUS_CORRIDOR_PROTOCOL.md. Results are written to results/ambiguous_corridor.json and results/ambiguous_corridor.md.

## Final v1.1 evidence

- **540 episodes:** 30 paired seeds across three conventional scenarios and one spoofed/stale occupancy scenario.
- **Conventional scenarios:** A*, Dijkstra, D* Lite, and SENTIENCE each completed 30/30 tasks in static, dynamic-closure, and repeated-closure grids.
- **Spoofed occupancy:** D* Lite + Simple Trust recorded 30 blocked-action attempts (one per seed); SENTIENCE full recorded 0. All six systems/variants in this scenario completed 30/30 tasks.
- **2×2 ablation:** full, no-map-memory, no-source-trust, and neither all recorded 30/30 completions and zero blocked actions. This scenario therefore does **not** establish incremental benefit from memory or trust; fail-closed handling of unknown occupancy is sufficient for this test.
- **Path quality:** all completed routes had a path-cost / Oracle ratio of 1.0 in this grid workload. This is a narrow deterministic result, not a general optimality guarantee.

The spoofed scenario uses one structured beacon, a calibration claim, then one false-open claim. It is not a physical radio, sensor-noise, networking, natural-language, or multi-source deception model.

## Latency interpretation

On the recorded GitHub-hosted Linux run:

- SENTIENCE Python integration-path mean: approximately **0.50–0.51 ms**.
- Native C++17 tick mean: approximately **0.0054–0.0062 ms**.
- Estimated Python/object/ctypes integration portion: approximately **0.495–0.509 ms**.
- Wrapper p95 was approximately **0.52–0.55 ms**; native tick p95 approximately **0.010–0.017 ms**.

The wrapper includes Python observation-object construction and ctypes integration. The native tick is timed inside C++17. Python A*/Dijkstra/D* Lite timings are not a same-language comparison to the native C++ tick. The report includes mean, SD, p50, p95, and p99 for each timing boundary. No algorithmic speed-superiority claim is made.

## Reproduction environment

- GitHub-hosted Linux x86-64, 4 vCPUs, approximately 16.8 GB RAM.
- Python 3.12.16; GCC 13.3.0; C++17; -O3.
- Process-wide peak RSS: approximately 29.3 MB.
- The run records the exact source commit, native library SHA-256, environment, and seed/scenario manifest.

## Safety changes evaluated

- Unknown and explicitly UNKNOWN cells are non-traversable.
- Frontier progress uses only already observed, known-free cells; the planner does not emit a move into an unknown neighbor.
- Low-confidence source claims are retained as evidence candidates but cannot be traversed.
- Direct hard obstacles are held in a sparse cache outside belief consolidation. If the cache reaches capacity, navigation latches closed instead of silently forgetting an obstacle.
- Known hazards are blocked when their documented damage plus a 10%-of-maximum-energy reserve (minimum 5 energy units) meets or exceeds current energy.
- Map-memory and source-trust ablations are independently controlled; lite_mode is not used as an ablation.

These are software safeguards. The host still owns current-sensor validation, robot-footprint collision checking, localization, braking distance, motion control, emergency stop, and actuation.

## Existing project components inspected

- sentience/ground_robot_sim.py: continuous 2-D differential-drive simulator with synthetic LiDAR and a host-side fail-closed safety gate; dynamics are simplified and not physically validated.
- sentience/embodied_sim.py: deterministic grid-world contract harness; not a physical robot simulator.
- sentience/native_bridge.py: ctypes bridge to the native C++17 core.
- sentience/core/native/Makefile and CMakeLists.txt: native build definitions.

## Reproduction

Run from this directory on Linux with Python 3.9+ and pytest installed:

    make reproduce

The command rebuilds the native library from source, runs the paired seed set, and generates results/raw.jsonl, results/RESULTS.md, results/environment.json, and results/scenarios.json.

## Explicit limitations

- No physical robot, ROS 2/Nav2, Gazebo, real LiDAR/camera data, localization stack, continuous dynamics, multi-robot MAPF, or hardware safety qualification.
- No C++ A*/D* Lite baselines yet; cross-language timing cannot establish algorithmic speed superiority.
- The Oracle has full ground truth and is an offline lower-bound reference.
- The spoofed-occupancy model is deliberately small and structured; the single-scenario ablation shows no incremental task-success/blocked-action benefit from memory or trust.
- A safety-cache overflow intentionally stops navigation until reset; this is fail-closed behavior, not a guarantee of continued task completion.
- The native core does not replace a robot safety controller or host-side action validation.
