# BURHAN — Six Independent Keys / Six Independent Goals

An isolated Unity 2021.3.45f1 project for the six-NPC one-to-one objective acceptance scenario. It consumes the canonical in-repository package at `burhan/bridges/unity/SentienceCognitiveAI`; it does not copy or modify the existing 15x15 qualification project.

## Open in Unity

1. Open Unity Hub.
2. Choose **Add** → **Add project from disk**.
3. Select `examples/unity/SixKeySixGoalAcceptance/`.
4. Open with **Unity 2021.3.45f1 LTS**.
5. Wait for Package Manager resolution and C# compilation.
6. Enter Play Mode. The runtime bootstrap creates the 32x32 arena, bakes a NavMesh, validates all twelve route legs, and spawns six NPCs.
7. To run automated acceptance, open **Window → General → Test Runner → PlayMode** and run `SixKeySixGoalPlayModeTests`.

The original `SentienceNavMesh3DLatestDemo` project remains unchanged. Run its existing `MovementExecutorPlayModeTests` and `NpcBrainEndToEndPlayModeTests` separately to check for regressions.

## Objective assignment

| NPC | Start | Assigned key | Assigned goal |
|---|---:|---:|---:|
| 0 | (2, 2) | (2, 8) | (2, 28) |
| 1 | (7, 2) | (7, 8) | (7, 28) |
| 2 | (12, 2) | (12, 8) | (12, 28) |
| 3 | (17, 2) | (17, 8) | (17, 28) |
| 4 | (22, 2) | (22, 8) | (22, 28) |
| 5 | (27, 2) | (27, 8) | (27, 28) |

The arena uses six separated NavMesh lanes, five full-height divider walls, and staggered barriers at rows 15 and 22. Each lane has a distinct start, key, and goal. Before spawning NPCs, the demo checks that each start→key and key→goal NavMesh route is complete.

## Objective isolation

Each NPC receives the same static 32x32 walkability map, but its observation exposes only its own key and its own goal as objective tiles. Its `ActiveGoal` is bound to its assigned goal. The same assignment predicates gate key collection and goal completion at runtime. The brain still chooses grid steps; the real `MovementExecutor` and `NavMeshAgent` perform movement.

This test intentionally supplies a globally known static map so that the acceptance target is objective isolation and concurrent execution, not fog-of-war exploration. It does not script NPC routes or teleport agents to keys/goals.

## Acceptance checks

The PlayMode suite requires:
- six distinct NPCBrain instances and six agents registered on the runtime NavMesh;
- six physical key markers and six physical goal markers at unique coordinates;
- all twelve NavMesh route legs complete before the simulation begins;
- six independent brain decision loops;
- all six NPC transforms physically displaced from their spawn positions;
- each NPC to collect its assigned key and reach its assigned goal;
- exact 6/6 key collection and 6/6 goal completion, with per-NPC runtime reports.

Negative tests reject duplicate key coordinates, duplicate goal coordinates, another NPC's key, and another NPC's goal.

## Evidence boundary

The test source and CI compilation do not establish that Unity Editor PlayMode completed. Record the Unity Test Runner result on the branch's exact commit before treating the six-task acceptance as passed. This project uses the managed C# NPCBrain path; it does not validate the Windows native DLL or native P/Invoke path.
