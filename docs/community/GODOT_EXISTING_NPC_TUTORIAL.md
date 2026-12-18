# BURHAN Godot Existing-NPC Integration

BURHAN was previously named SENTIENCE. The Godot source paths and extension identifiers retain legacy `sentience` names.

## ملخص بالعربية

يوضح هذا الدليل مسار GDExtension وGDScript المتاح لربط BURHAN بشخصية موجودة في Godot، مع إبقاء الحركة والفيزياء والتنفيذ داخل اللعبة.

## Runtime evidence

The project owner supplied a screenshot showing a running Godot 4 demo with Guard Alpha, Scout Beta, and Runner Gamma status panels. This is visual evidence for that demo run. It does not independently establish a clean-machine build, every Godot 4 minor version, exported builds, all operating systems, or 3D support.

## Current source entry points

- `sentience/community/godot/SentienceGDExtension/CMakeLists.txt`
- `sentience/community/godot/SentienceGDExtension/src/sentience_gdextension.cpp`
- `sentience/community/godot/SentienceGDExtension/src/register_types.cpp`
- `sentience/community/godot/SentienceGDExtension/src/sentience_npc_adapter.cpp`
- `sentience/community/godot/SentienceDemo/addons/sentience_ai/nodes/sentience_existing_npc_bridge.gd`
- `sentience/community/godot/SentienceDemo/addons/sentience_ai/sentience_native.gdextension`

## Supported source path and limits

The current GDScript bridge exports `existing_npc: Node2D`. The documented typed attachment path is therefore `Node2D` / `CharacterBody2D`. A typed `Node3D` / `CharacterBody3D` adapter and separate 3D demo are not established.

The observation source and action executor are game-owned Nodes. The host game must implement the executor and route requests into the NPC's existing movement/controller system. BURHAN must not directly take over the body's transform, velocity, collision, physics, or animation.

## GDExtension build path

With an installed `godot-cpp` checkout compatible with the selected Godot version:

```sh
cmake -S sentience/community/godot/SentienceGDExtension \
  -B sentience/community/godot/SentienceGDExtension/build \
  -DGODOT_CPP_PATH=/path/to/godot-cpp \
  -DCMAKE_BUILD_TYPE=Release
cmake --build sentience/community/godot/SentienceGDExtension/build --config Release
godot4 --headless --path sentience/community/godot/SentienceDemo --quit
```

This is the documented build/run procedure, not a claim that every target has passed. Record the exact Godot version, godot-cpp revision, compiler, OS, architecture, command exit codes, and logs for each qualified target.

## Existing NPC integration contract

1. The game produces structured observations from its own world state.
2. The bridge passes observations to BURHAN and obtains a proposed decision.
3. The game-side executor validates the proposal against current game rules.
4. The existing controller performs movement/action execution.
5. The executor reports truthful terminal feedback for the decision ID.

The host remains responsible for permissions, movement, collision, physics, animation, and side effects. A proposed decision is not authorization to execute it.

## Qualification checklist

- [ ] Clean checkout imports in the exact declared Godot version without manual source edits.
- [ ] GDExtension builds against the recorded godot-cpp revision.
- [ ] Headless project startup succeeds and logs are retained.
- [ ] Graphical editor run succeeds and logs/recording are retained.
- [ ] Existing `CharacterBody2D` NPC integration uses a game-owned executor.
- [ ] Accepted, rejected, completed, interrupted, failed, cancelled, duplicate, and stale feedback paths are tested.
- [ ] Missing/incompatible extension behavior leaves the host NPC under its original controller.
- [ ] Exported project runs on each declared OS/architecture.
- [ ] Performance and memory are measured on named hardware under a reproducible workload.
- [ ] Binary hashes, source commit, compiler/toolchain, godot-cpp revision, dependency inventory, and license notices are retained.

## Production scope

Until the checklist is completed, describe Godot support as **implemented with a demonstrated Godot 4 sample**, not as universally production-qualified. Do not advertise 3D support or untested Godot versions/platforms.
