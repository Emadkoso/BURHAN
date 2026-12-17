# SENTIENCE Robotics Benchmark v1

This directory defines a reproducible, offline warehouse-grid evaluation of the existing native SENTIENCE NPC core. It is a software benchmark, not a physical-robot qualification, ROS 2 integration, or safety certification.

## Evidence status

- **Design:** preregistered in [PROTOCOL.md](PROTOCOL.md).
- **Implementation:** paired warehouse-grid runner and reference planners are present; runtime qualification is pending CI/reproduction.
- **Results:** none. No performance or superiority claim is made.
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

It must build the native library from source, record environment metadata, run paired deterministic seeds, preserve per-episode raw records, and generate a report from those records. The runner writes results/raw.jsonl, results/RESULTS.md, results/environment.json, and results/scenarios.json. No results are claimed until the command completes successfully on a recorded Linux build environment.
