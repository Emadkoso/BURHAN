# Humanoid Daily-Life Simulation v1

## Scope

This offline scenario harness adds a humanoid-shaped task agent to a small
multi-room household world. It exercises the SENTIENCE Observe -> Decide ->
Feedback boundary with repeatable daily-life task sequences.

## Included

- A 16-landmark articulated-body kinematic proxy (pelvis, torso, head,
  shoulders, elbows, wrists, hips, knees, ankles).
- Multi-room floor plan, circular furniture obstacles, portable household
  objects, and moving simulated people.
- Task lifecycle for navigation, picking, placing, and waiting.
- Host-side checks for stale perception, energy reserve, balance margin,
  furniture clearance, room boundaries, and human personal space.
- Task completion/failure logs, path length, simulated duration, and a
  stable SHA-256 state digest for replay comparison.
- A deterministic sample household schedule with object-handling tasks.

## Important model limitations

This is a **2-D task and kinematic proxy**, not a full 3-D humanoid physics
simulation. Joint landmarks are derived from the root pose; they do not model
joint torques, muscle actuation, compliant contact, foot-ground dynamics,
grasp forces, deformable objects, visual rendering, or realistic human
biomechanics. The energy and balance values are illustrative software
signals, not calibrated physical quantities.

The simulator has no hardware, external network, ROS, actuator, or real-time
control interface. Adapter intents are descriptive only. The host simulator
retains command authority and stops conservatively when required observations
or clearances are unavailable. This is not a safety certification and does
not demonstrate real-world human-robot interaction safety.

## Run

```bash
python -m pytest tests/test_humanoid_daily_life_sim.py -v
```

## CI validation

The dedicated regression suite is `tests/test_humanoid_daily_life_sim.py`; it is run by the PR #91 CI gate on Python 3.9–3.12.

## Next fidelity boundary

A subsequent research stage could introduce a separately validated 3-D rigid
body engine, explicit joint constraints, contact/friction models, a sensor
rendering pipeline, and benchmark scenarios with independently specified
reference outcomes. Results must be compared against that simulator before
claiming physical fidelity.
