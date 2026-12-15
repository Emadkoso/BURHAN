# Full-world adversarial scenario gate

## Purpose
This gate exercises the native `NPCBrain.step()` loop inside a deterministic, mutable grid world. It advances actual position, energy, damage, cache collection, and environmental feedback rather than testing isolated components only.

## Scenario pressure
- Partial resource budget: NPC starts at 60% energy and must identify and collect a known cache before completing its goal.
- Conflicting witnesses: two sources make incompatible claims about the same tile; direct observation resolves both claims and updates source trust.
- Hazard avoidance: a direct corridor contains costly hazards; the agent must reach the goal without taking damage.
- Dynamic navigation: a wall appears during the episode and the world reports the changed geometry.
- Four fixed seeds plus an exact semantic-trace replay check.

## Acceptance
For all four preregistered seeds: reach the goal, collect the cache, avoid all hazard damage and wall collisions, resolve both witness claims, and assign lower trust to the contradicted source. A repeated fixed-seed run must produce the same semantic trace; wall-clock timing is excluded.

## Evidence boundary
This is an integration scenario for SENTIENCE's Python NPCBrain and this harness's grid-world rules. It is not Unity/Godot runtime evidence, a production-game test, or a head-to-head comparison against commercial Behavior Tree/GOAP products. The harness does not claim that its small synthetic world represents all game genres.
