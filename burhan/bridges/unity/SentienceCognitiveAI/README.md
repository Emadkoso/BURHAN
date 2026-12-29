# BURHAN NPC Brain for Unity

BURHAN NPC Brain is a Unity package for embedding a bounded, stateful cognitive decision layer in game NPCs. It maintains a per-agent world-belief model, evaluates observations, plans grid actions, tracks prediction outcomes, and exposes structured commands to the host game.

**Package ID:** `com.entity8.sentience-cognitive-ai`  
**Package metadata version:** `2.0.0`  
**Declared Unity baseline:** `2021.3` (Unity 2021.3 LTS)  
**C# namespace:** `Sentience.CognitiveAI`

This README documents the package currently present in this repository. It does not announce a public commercial release, establish a price, or represent a third-party certification.

## What is included

- Managed C# cognitive core: `NPCBrain`, belief store, homeostasis, navigation, prediction, self-model, and anti-stuck components.
- Unity-facing `SentienceAgent` and `SentienceConfig` components for the included Tilemap demonstration path.
- Existing-NPC bridge components for a host-provided observation source and action executor.
- A NavMesh reference sample under `Samples~/ExistingNpcNavMesh`.
- Native adapter interop sources and the native plugin files currently present in the package tree.
- Editor tooling and Unity assembly definitions.

The managed `NPCBrain` path and native existing-NPC bridge are distinct integration paths. `SentienceAgent` uses the managed C# brain and its own sample movement routine. `SentienceExistingNpcBridge` uses the native adapter and delegates actual movement to the host's `ISentienceActionExecutor`. Do not treat these paths as interchangeable.

## Requirements and compatibility

- Unity 2021.3 LTS is the declared package baseline.
- The package declares Unity Tilemap and AI module dependencies in `package.json`.
- The existing-NPC NavMesh sample additionally requires a baked 3D NavMesh and the Unity AI Navigation package/module compatible with the consuming editor.
- The managed NPCBrain path does not require the native plugin.
- The native existing-NPC bridge requires a compatible native library at runtime. At the audited repository revision, the package tree contains `Plugins/x86_64/libsentience_core.so`; the Windows DLL named by the package license and a macOS library were not present in that package directory. See [release readiness](Documentation~/RELEASE_READINESS.md).

The repository's six-NPC/six-key/six-goal acceptance project is a separate qualification project, not a dependency of this package.

## Installation

### Local package path (recommended for repository contributors)

Add the package to the consuming Unity project's `Packages/manifest.json`. Adjust the relative path for your directory layout:

```json
{
  "dependencies": {
    "com.entity8.sentience-cognitive-ai": "file:../../BURHAN/burhan/bridges/unity/SentienceCognitiveAI"
  }
}
```

### Git URL (repository branch)

Unity Package Manager can install the package subdirectory from the repository:

```text
https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main
```

This follows the mutable `main` branch. It is suitable for evaluation, not a reproducible production pin. A dedicated immutable release tag and verified package artifact have not yet been published for this Unity package.

See [installation guide](Documentation~/INSTALLATION.md) for the Package Manager UI workflow and validation steps.

## Quick start: managed NPCBrain API

The minimal managed API creates one brain per NPC, supplies an observation, and receives a command. The host game remains responsible for validating and executing that command.

```csharp
using System.Collections.Generic;
using Sentience.CognitiveAI;
using UnityEngine;

public sealed class NpcBrainDriver : MonoBehaviour
{
    private NPCBrain brain;
    private int step;

    private void Awake()
    {
        brain = new NPCBrain(seed: 42, maxEnergy: 100f);
    }

    public NPCCommand Think(Vector2Int gridPosition, float energy)
    {
        var observation = new WorldObservation
        {
            Step = step++,
            Position = new Coord(gridPosition.x, gridPosition.y),
            Energy = energy,
            MaxEnergy = 100f,
            VisibleCells = new List<CellPerception>
            {
                new CellPerception
                {
                    X = gridPosition.x,
                    Y = gridPosition.y,
                    TileType = TileType.Empty
                }
            }
        };

        return brain.Step(observation);
    }
}
```

This example demonstrates the cognitive API only. It does not implement a movement executor, collision handling, animation, inventory, or game-side action authorization. See [API reference](Documentation~/API.md) and the included NavMesh sample for the existing-NPC integration contract.

## Integration boundary

BURHAN proposes structured actions; the host game owns consequential execution. The host must:
- capture observations from authoritative game state;
- validate each requested action against game rules and permissions;
- execute movement and interactions through its existing systems;
- report actual outcomes rather than treating a decision or acceptance acknowledgement as completion.

For the native bridge, implement `ISentienceObservationSource` and `ISentienceActionExecutor`, then configure `SentienceExistingNpcBridge`. The sample adapter is a reference for grid-aligned top-down X/Z scenes, not a universal controller.

## Tests and qualification

- The repository contains managed/native bridge checks and Unity test projects.
- The six-NPC independent-objective acceptance scenario was merged in PR #365; its successful Unity run is based on the project owner's manual Test Runner confirmation.
- CI success, portable .NET compilation, and Unity Editor PlayMode execution are different evidence classes.
- No claim is made here that every Unity version, operating system, architecture, or exported player target has been validated.

## Documentation

- [Installation](Documentation~/INSTALLATION.md)
- [API reference](Documentation~/API.md)
- [Release notes draft](Documentation~/RELEASE_NOTES.md)
- [Component/dependency inventory (provisional)](THIRD_PARTY.txt)
- [Commercial release readiness and blockers](Documentation~/RELEASE_READINESS.md)
- [Existing NPC + NavMesh sample](Samples~/ExistingNpcNavMesh/README.md)
- [Repository Unity quickstart](../../../../docs/UNITY_QUICKSTART.md)
- [Native NPC adapter ABI](../../../../docs/UNIVERSAL_NPC_ADAPTER.md)

## Licensing

The package currently contains a package-level commercial customer license and a separate notice, while the repository root also contains an MIT license. The package license explicitly preserves prior open-source grants and references a third-party inventory file that was not found at the audited package path. The legal and provenance position is therefore not represented as cleared for a paid standalone SDK release. Read [release readiness](Documentation~/RELEASE_READINESS.md) and obtain qualified legal review before offering commercial terms.

## Support boundary

This repository documents the package implementation and sample integration. It does not establish a paid support SLA, response-time commitment, compatibility guarantee beyond the declared Unity baseline, or warranty beyond the applicable license terms.