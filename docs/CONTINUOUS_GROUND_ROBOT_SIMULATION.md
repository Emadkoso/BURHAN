# Continuous Ground Robot Simulation v1

## Purpose

This offline simulator raises the embodied contract from a discrete grid to a
continuous 2-D differential-drive host. It is intended for repeatable software
experiments with SENTIENCE's Observe -> Decide -> Feedback boundary.

## Included model

- Fixed-step differential-drive motion with bounded wheel speed and wheel
  acceleration, midpoint integration, and deterministic substeps.
- Circular robot footprint, circular static/moving obstacles, world boundaries,
  swept-segment collision checks, and deterministic obstacle edge reflection.
- 2-D ray-cast LiDAR with configurable beam count/range and explicit dropped
  beams; sensor frames can be marked stale for fail-closed policy tests.
- Simplified battery-energy accounting and a host-side command gate for stale
  sensors, insufficient LiDAR coverage, near obstacles, and battery reserve.
- Stable SHA-256 state digests and deterministic command replay.

## Ownership and safety boundary

SENTIENCE receives sensor observations through `UniversalEmbodiedAdapter`.
The host simulator independently validates requested wheel speeds and applies
its safety policy. The adapter does not actuate anything.

This is a deliberately simplified kinematic software model. It is **not** a
validated physical dynamics model, calibrated sensor model, certified safety
system, real-time controller, or evidence of real-world collision avoidance.
It has no hardware, ROS, PX4, network, or external simulator dependency.
The battery model is illustrative and must not be used to estimate real
vehicle endurance.

## Run tests

```bash
python -m pytest tests/test_ground_robot_sim.py tests/test_embodied.py tests/test_embodied_sim.py -v
```

## Suggested experiment

Run a fixed sequence of wheel-speed requests twice and compare the final
state digests. Then introduce stale sensor frames, dropped LiDAR beams, a
moving obstacle, or a low battery reserve and verify that the host gate
rejects motion deterministically.

## Next validation boundary

A higher-fidelity phase should compare this model against a separately
validated simulator and documented reference trajectories before any
hardware-facing integration is considered.
