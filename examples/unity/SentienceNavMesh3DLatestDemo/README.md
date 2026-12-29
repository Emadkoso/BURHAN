# BURHAN — Latest NPCBrain 3D NavMesh Qualification Demo

This is a **new, standalone Unity project** based on the supplied `SENTIENCE_Unity_NavMesh3D_Demo`, but it resolves the NPC Brain package directly from the current BURHAN repository source.

## Version and package source

- Unity Editor: **2021.3.45f1 LTS**.
- Unity package: `com.entity8.sentience-cognitive-ai`.
- Package source: `../../../../burhan/bridges/unity/SentienceCognitiveAI` (the current in-repository package, not a copied package snapshot).
- Runtime brain: `Sentience.CognitiveAI.NPCBrain`.
- The package includes the current bounded semantic-memory implementation and current C# NPCBrain source from this repository.

Do not copy an older `Packages/com.entity8.sentience-cognitive-ai` folder into this project. The manifest intentionally links to the canonical package in `burhan/bridges/unity/SentienceCognitiveAI`.

## Open and run

1. Pull the latest `main` branch of BURHAN in GitHub Desktop.
2. In Unity Hub choose **Add** → **Add project from disk**.
3. Select `examples/unity/SentienceNavMesh3DLatestDemo/`.
4. Open with **Unity 2021.3.45f1**.
5. Wait for Package Manager resolution and C# compilation.
6. Open `Assets/Scenes/SentienceNavMesh3DLatestDemo.unity`.
7. Press **Play**. The demo bootstraps its 3D world, bakes a runtime NavMesh, and spawns six NPCs.

## What the test exercises

- Six independent instances of the current C# `NPCBrain`.
- Partial grid observations (fog-of-war radius) supplied to each brain.
- Brain decisions translated into Unity `NavMeshAgent` movement.
- Key acquisition, locked-door navigation, hazards, energy caches, and a goal.
- Deceptive and honest sign claims as evidence inputs.
- A runtime carving NavMesh obstacle introduced during the run.
- On-screen cognitive tick, goal, key, and deception counters.

The cognitive layer chooses grid-step actions; Unity's `NavMeshAgent` performs movement. This keeps the host in control of execution and feeds movement outcomes back to the brain on later observations.

## Edit Mode tests

Open **Window → General → Test Runner → EditMode** and run all tests. The tests exercise the current package API, direct-observation semantic memory/provenance, and per-NPC belief isolation.

## Managed Edit Mode lifecycle and decision-registry tests

The Edit Mode suite also contains focused managed-C# tests for:

- episode reset clearing episode-local beliefs while preserving source trust by default;
- explicit source-trust discard on reset;
- rejecting zero and duplicate decision IDs and ignoring unknown IDs;
- consuming terminal decision feedback exactly once in the pending-decision registry.

These tests exercise the managed C# package and registry only. Additional bridge Edit Mode tests inject a fake adapter at the managed adapter boundary and exercise observation rejection/null frames, executor failure/exception feedback, duplicate/unknown decision handling, exactly-once terminal feedback, and the no-adapter/no-movement behavior. The native adapter implementation and C ABI remain separate. These Unity Edit Mode tests are authored but require Unity Editor Test Runner execution before they can be reported as passing.

## Play Mode end-to-end acceptance

Open **Window → General → Test Runner → PlayMode** and run
`NpcBrainEndToEndPlayModeTests`. This test instantiates the actual qualification
demo and requires all six configured NPCs to:

- spawn with an independent managed `NPCBrain` instance;
- register successfully on the runtime NavMesh;
- execute at least one real cognitive `Step` and produce a command;
- continue advancing the cognitive tick loop;
- cause at least one real Unity Transform to move through the brain-selected command and `MovementExecutor`/`NavMeshAgent` path.

The test reads narrow, read-only runtime diagnostics from the demo. It does not
mock the brain, the NavMesh, or the decision loop. The separate
`MovementExecutorPlayModeTests` continue to verify physical movement,
arrival synchronization, rejected destinations, and command replacement.

## Evidence boundary

This project is a managed C# / Unity integration test. It does **not** load or validate the Windows native `sentience_core.dll`; the repository package currently carries the Linux x86_64 native library only. Do not report Windows native P/Invoke as tested by this project.

A repository commit and successful static/package checks do not substitute for opening this project in the Unity Editor, completing C# compilation, running the Edit Mode tests, and observing a Play Mode run on the target Windows machine.
