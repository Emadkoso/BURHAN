# SENTIENCE Robotics Benchmark v1.1

This directory defines a reproducible, offline warehouse-grid evaluation of the existing native SENTIENCE NPC core. It is a software benchmark, not a physical-robot qualification, ROS 2 integration, or safety certification.

## Evidence status

- **Design:** preregistered in [PROTOCOL.md](PROTOCOL.md).
- **Implementation:** paired warehouse-grid runner and reference planners are present. GitHub Actions successfully rebuilt the native library, passed the benchmark tests, and reproduced 360 episode records on the recorded Linux runner (PR head `185e9b6`; merge-test commit `af408ba`).
- **Initial v1 result:** 30/30 task successes for all four systems in each of the three included scenarios; all completed paths matched the Oracle path cost; SENTIENCE recorded zero blocked moves after correcting the benchmark memory capacity. This is parity on this limited grid task set, not superiority.
- **Hardware:** must be recorded by the machine that runs the benchmark; repository-hosted source inspection cannot establish the user's CPU or runtime environment.

## Existing project components inspected

- `sentience/ground_robot_sim.py`: continuous 2-D differential-drive simulator with synthetic LiDAR and a host-side fail-closed safety gate. Its own module docstring explicitly says its dynamics are simplified and not physically validated.
- `sentience/embodied_sim.py`: deterministic grid-world contract harness; not a physical robot simulator.
- `sentience/native_bridge.py`: ctypes bridge to the native C++17 core, including `NativeNPCBrain`, `WorldObservation`, and source-trust inspection.
- `sentience/core/native/Makefile` and `CMakeLists.txt`: reproducible native library build definitions.

## Scope gate

The current native core consumes discrete grid observations, not warehouse camera/LiDAR point clouds or continuous robot poses. The existing `lite_mode` disables several subsystems together; it is **not** a valid isolated Beta Trust ablation. A dedicated trust-disable control and a validated memory-disable control are required before those ablations can be reported.

Do not interpret the current embodied adapter as a robot controller. The host owns collision checking, command validation, motion control, emergency stop, and actuation.

## Reproduction target

Run from this directory on Linux with Python 3.9+ and pytest installed:

```sh
make reproduce
```

It must build the native library from source, record environment metadata, run paired deterministic seeds, preserve per-episode raw records, and generate a report from those records. The runner writes results/raw.jsonl, results/RESULTS.md, results/environment.json, and results/scenarios.json. The v1.0 run is historical. v1.1 adds fail-closed unknown handling, a non-consolidated obstacle cache with overflow latch, independent map-memory/source-trust switches, a staged spoofed-occupancy scenario, D* Lite + Simple Trust, and explicit latency percentiles. The v1.1 run is pending. SENTIENCE's C++ tick time averaged about 0.0048–0.0051 ms; its Python-to-ctypes call averaged about 0.481–0.485 ms. A* Python planner-call time averaged about 0.045–0.047 ms, while D* Lite averaged about 0.050–0.055 ms after charging initialization and map updates. The wrapper measurement is not directly comparable to the Python-only planner-call measurements; hosted-runner load also affects timings. No superiority claim is made.
