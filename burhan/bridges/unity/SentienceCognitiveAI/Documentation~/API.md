# API reference

This reference describes the Unity package source at the repository revision audited for this documentation. The public C# namespace is `Sentience.CognitiveAI`; native bridge contracts are in the related `Sentience.CognitiveAI.Integration` and `Sentience.CognitiveAI.Native` namespaces.

## Managed cognitive API

### `NPCBrain`

Constructor:

```csharp
NPCBrain(
    int seed = 0,
    float maxEnergy = 100f,
    BudgetConfig budget = null,
    bool persistTrust = true)
```

Primary method:

```csharp
NPCCommand Step(WorldObservation observation)
```

Lifecycle and diagnostics methods:
- `ResetEpisode(float maxEnergy = 100f, bool? preserveSources = null)`
- `FinalizeEpisode(string scenario, bool success, int steps)`
- `ComputeLocalUnknownRatio(WorldObservation observation)`
- `MemoryFootprintKb()`

Selected readable state:
- `Seed`
- `Budget`
- `PersistTrust`
- `Beliefs`
- `Homeostasis`
- `Navigator`
- `AntiStuck`
- `Prediction`
- `SelfModel`
- `Meta`
- `LastTickTimeMs`
- `TickTimesMs`

Create one independent `NPCBrain` instance per NPC. Supply a new, authoritative `WorldObservation` for each cognitive step. The managed brain returns a command; it does not own a Unity Transform, Rigidbody, Animator, NavMeshAgent, or game action executor.

### Observation and result types

The principal data types are:

- `WorldObservation`: step, grid position, energy, max energy, visible cells, last action event, last damage, optional active goal, key state, goal-reached state, and scenario name.
- `CellPerception`: grid coordinates, `TileType`, optional overlay/sign information, source identifier, hazard damage, relay state, and gate state.
- `Coord`: immutable integer X/Y grid coordinate.
- `NPCCommand`: action, optional target, intent reason, confidence, stress, stuck-escape flag, algorithm, expanded-node count, tick time, subgoal, and information-loss flag.
- `ActionType`: cardinal movement, wait, or interact.
- `BudgetConfig`: bounds for search, belief updates/storage, replanning, uncertainty radius, and retained histories.

The host owns coordinate mapping and must ensure that the observation's grid convention matches the game world.

### Minimal decision loop

```csharp
var brain = new NPCBrain(seed: 42, maxEnergy: 100f);
var observation = new WorldObservation
{
    Step = 1,
    Position = new Coord(1, 1),
    Energy = 100f,
    MaxEnergy = 100f,
    VisibleCells = new List<CellPerception>
    {
        new CellPerception { X = 1, Y = 1, TileType = TileType.Empty },
        new CellPerception { X = 2, Y = 1, TileType = TileType.Goal }
    }
};

NPCCommand command = brain.Step(observation);
// Validate and execute command.Action using the game's own systems.
// Feed the actual resulting world state into the next WorldObservation.
```

This is a decision example, not a complete movement implementation. In particular, do not report a successful move merely because `Step` returned a movement command.

## Unity components

### `SentienceAgent`

A Tilemap-oriented demonstration component. It creates a managed `NPCBrain`, samples visible cells from configured Tilemap references, calls `StepTick()`, and runs its own simple demo execution routine. It is useful as a compact example but should not be mistaken for a reusable production movement controller.

### `SentienceConfig`

A ScriptableObject containing energy, cognitive budget, vision-radius, and source-trust persistence settings. It exposes `ToBudgetConfig()` for the managed path and `ToNativeBudgetConfig()` for the native path.

### `SentienceExistingNpcBridge`

A native-adapter bridge for an existing game-owned NPC. It expects:
- an observation source component implementing `ISentienceObservationSource`;
- an action executor component implementing `ISentienceActionExecutor`.

The bridge captures observations, obtains native decisions, registers pending decision IDs, submits action requests to the executor, drains feedback, and exposes cognitive-state save/restore operations. Actual movement and game-world side effects remain with the executor.

Relevant public members include:
- `CognitiveLayerAvailable`
- `PendingDecisionCount`
- `PendingDecisions`
- `TrySaveCognitiveState(out byte[] state)`
- `TryRestoreCognitiveState(byte[] state)`
- `ReportExecutionFeedback(SentienceDecisionId decisionId, SentienceAdapterFeedbackStatus terminalStatus)`
- `DetachCognitiveLayer()`

When native library creation fails, the bridge leaves the existing NPC under its original game systems and does not fall back to managed-brain movement.

## Native bridge contracts

The sample's adapter implements the package's observation-source and action-executor contracts. The host executor should:
1. validate the requested action using authoritative game rules;
2. submit or reject the request;
3. report Accepted as a nonterminal acknowledgement only after accepting it;
4. report the actual terminal result (Rejected, Completed, Interrupted, or Failed);
5. capture resulting world state in a later observation.

See [Universal NPC Adapter ABI](../../../../docs/UNIVERSAL_NPC_ADAPTER.md) for the native ABI lifecycle, decision IDs, feedback transitions, save/load format, and status codes.

## Threading and ownership

- Treat each managed `NPCBrain` as stateful and owned by one NPC decision loop.
- For the native adapter, serialize calls that share one native handle, including destruction.
- The game owns transforms, physics, navigation, animation, inventory, permissions, and action execution.
- Do not share mutable observation lists between concurrent NPC ticks unless the host guarantees safe ownership and immutability during each call.

## Compatibility policy

The package metadata declares Unity 2021.3 as its minimum baseline. This document does not claim compatibility with every later Unity release, scripting backend, platform, architecture, or exported-player configuration. Verify the exact Editor and player targets in the consuming project.