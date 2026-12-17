# Godot Existing-NPC Integration

## ملخص بالعربية

يوضح هذا الدليل مسار GDExtension وGDScript المتاح لـ Godot، وحدود التحقق لكل إصدار ومنصة.

## Runtime evidence boundary

A Godot 4.8 demo runtime screenshot is recorded in the repository. This is evidence for that demo run only; it does not establish every Godot version, platform, deployment configuration, or 3D integration path.

## Current source entry points

- `sentience/community/godot/SentienceGDExtension/CMakeLists.txt`
- `sentience/community/godot/SentienceGDExtension/src/sentience_gdextension.cpp`
- `sentience/community/godot/SentienceGDExtension/src/register_types.cpp`
- `sentience/community/godot/SentienceGDExtension/src/sentience_npc_adapter.cpp`
- `sentience/community/godot/SentienceDemo/addons/sentience_ai/nodes/sentience_existing_npc_bridge.gd`
- `sentience/community/godot/SentienceDemo/addons/sentience_ai/sentience_native.gdextension`

The current GDScript bridge exports `existing_npc: Node2D`, so it is suitable
at source level for a `Node2D` / `CharacterBody2D` hierarchy. It does **not**
currently support a `Node3D` / `CharacterBody3D` typed attachment. A separate
3D path and scene are not implemented.

The observation source and action executor are game-owned Nodes. No concrete
executor is present. It must route requests into the NPC's current movement
implementation; SENTIENCE must not modify the body, velocity, collision, or
animation itself.

## GDExtension build command

With an installed, matching Godot 4.3+ `godot-cpp` checkout:

```sh
cmake -S sentience/community/godot/SentienceGDExtension \
  -B sentience/community/godot/SentienceGDExtension/build \
  -DGODOT_CPP_PATH=/path/to/godot-cpp \
  -DCMAKE_BUILD_TYPE=Release
cmake --build sentience/community/godot/SentienceGDExtension/build --config Release
godot4 --headless --path sentience/community/godot/SentienceDemo --quit
```

These commands document one reproducible build path; they are not a claim
that every Godot target or both 2D and 3D node paths have been tested. The documented GDScript bridge currently targets the `Node2D` / `CharacterBody2D` path; a separate `Node3D` / `CharacterBody3D` adapter is not included.
