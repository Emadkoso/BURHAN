# SENTIENCE Godot 4.3+ Demo Project (v1.5.1-rc.1)

The repository includes a Godot GDExtension/GDScript demo. A runtime screenshot is recorded for Godot 4.8; this does not establish support for every Godot 4.3+ version, platform, or deployment configuration.

## ملخص بالعربية

هذا مشروع مصدر لتكامل SENTIENCE مع Godot عبر GDExtension وGDScript، مع لقطة تشغيل مسجلة لـ Godot 4.8 فقط.

## Attach to an existing NPC (C ABI adapter)

`SentienceExistingNpcBridge` is an additive bridge for an existing `Node2D` or
`CharacterBody2D`; it never writes the NPC transform or animation state. Add
the bridge as a child of the existing NPC, assign an observation-source node
and an action-executor node, and implement:

- `capture_sentience_observation() -> Dictionary` using only the currently
  supported grid/energy/goal/event fields.
- `request_sentience_action(decision: Dictionary) -> int`, which validates
  the request, hands it to the NPC's existing movement or behavior system,
  and returns the initial ABI feedback code (`0` accepted, `1` rejected, or a
  terminal result if the game can determine it immediately).
- Optional `cancel_sentience_action(high, low)` to ask that system to stop a
  superseded action.
- Call `report_execution_result(high, low, status)` with actual terminal
  status (`1` rejected, `2` completed, `3` interrupted, `4` failed).
- `save_cognitive_state()` returns `{status, state}`; pass that dictionary to
  `restore_cognitive_state()` and check the returned ABI status before treating
  the save or restore as successful.

The bridge reports `ACCEPTED` only when the game executor accepts the request.
It does not interpret acceptance as completion. If the GDExtension is absent,
the bridge logs a warning and leaves the existing NPC in control.

Build the GDExtension with a matching Godot 4.3+ `godot-cpp` checkout:

```sh
cmake -S sentience/community/godot/SentienceGDExtension \
  -B sentience/community/godot/SentienceGDExtension/build \
  -DGODOT_CPP_PATH=/path/to/godot-cpp \
  -DCMAKE_BUILD_TYPE=Release
cmake --build sentience/community/godot/SentienceGDExtension/build --config Release
```

The same command works on Linux, Windows (Visual Studio) and macOS; the
platform suffix in the library name follows the host. On macOS add
`-DCMAKE_OSX_ARCHITECTURES="arm64;x86_64"` to build the universal library that
`sentience_native.gdextension` names. CI builds all three in
`.github/workflows/native-cross-platform.yml`.

The build writes the extension library into `SentienceDemo/addons/sentience_ai/bin`; the `sentience_native.gdextension` manifest in the demo addon loads that library.

The adapter exposes the native SENTIENCE decision lifecycle to the existing NPC bridge while leaving movement and game-state authority with the host game.

## Setup Instructions (Godot 4.3 or Newer)
1. Open **Godot 4.3+** → **Import** → select `sentience/community/godot/SentienceDemo/project.godot`.
2. Build the GDExtension using the command above; CMake places the native library in the demo addon's `bin` directory.
3. Confirm the `sentience_native.gdextension` manifest is present in `addons/sentience_ai/`.
4. Press **F5** (Run Project) to launch `scenes/SentienceDemo.tscn`.
5. Headless verification command (locally):
   ```bash
   godot4 --headless --path sentience/community/godot/SentienceDemo --quit
   ```

## Verified Runtime Execution (Godot 4.8)

![SENTIENCE Godot 4.8 Demo Running](../../../../docs/media/godot_demo_verified.png)
