# Humanoid 3-D Physics Sandbox v1

## Purpose

This optional module adds a real 3-D rigid-body simulation backend using
MuJoCo. It complements, rather than replaces, the deterministic 2-D household
task planner. The model contains a pelvis, torso, head, articulated arms and
legs, gravity, collision geometry, and a ground plane.

## Install and test

The core SENTIENCE package remains dependency-free. Install the optional
physics backend with:

```bash
pip install ".[physics3d]"
python -m pytest tests/test_humanoid_3d_physics.py -v
```

## What this validates

- MJCF model parsing and articulated rigid-body construction.
- 3-D generalized-coordinate and velocity state evolution under gravity.
- Contact generation against the floor.
- Finite-state checks, bounded simulation steps, and same-build replay digests.

## Explicit limits

This is a software-only physics sandbox, not a full humanoid robot, learned
walking policy, validated biomechanics model, or human-robot safety system.
It has no actuators, control inputs, hardware, ROS, networking, camera pipeline,
or real-time interface. The body is a simplified capsule/box test model. The
simulation does not establish safe interaction with people or validate any
physical robot.

Determinism is asserted only for identical runs in the same MuJoCo build and
runtime environment. Cross-version and cross-platform bitwise equivalence is
not claimed. The existing 2-D household simulator remains the task-level
scenario harness; this module currently supplies 3-D physics/contact evidence,
not household-task autonomy.
