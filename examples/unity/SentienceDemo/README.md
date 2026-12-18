# BURHAN Unity Demo Project

## Compatibility
- Unity Editor: **2021.3.45f1 LTS** (the version recorded in `ProjectSettings/ProjectVersion.txt`).
- Package: `com.entity8.sentience-cognitive-ai`.
- The package is resolved directly from this repository; no stale `sentience/bridges` path and no separate package download are required.

## Open the project
1. Clone the BURHAN repository with GitHub Desktop.
2. In Unity Hub, choose **Add** → **Add project from disk**.
3. Select `examples/unity/SentienceDemo/`.
4. Open with Unity **2021.3.45f1**.
5. Wait for Package Manager resolution and C# compilation.
6. Open `Assets/Scenes/SentienceDemo.unity` and press **Play**.
7. Open **Window → General → Test Runner → EditMode** and run all Edit Mode tests.

## Package resolution
`Packages/manifest.json` references the in-repository package using:

```json
"com.entity8.sentience-cognitive-ai": "file:../../../../burhan/bridges/unity/SentienceCognitiveAI"
```

The relative path is resolved from the project's `Packages` directory. Keep the project inside the cloned repository; moving the demo folder outside the repository will break this local dependency. If Unity was already open while the manifest changed, close the project and reopen it from Unity Hub, or use **Window → Package Manager** and refresh the package list.

## What this project validates
- Unity project import and local UPM package resolution.
- Managed C# runtime compilation.
- Demo scene execution and the NPC lifecycle covered by the Edit Mode tests.
- Existing-NPC bridge API compilation and test coverage where included in the test assembly.

## Windows native-library limitation
The repository currently includes a Linux x86_64 native library in the Unity package. The Windows native adapter DLL is not included in this package path at present. Therefore:
- A successful Windows Editor import, C# compilation, Play Mode demo, and Edit Mode test run validate the **managed Unity integration**.
- They do **not** validate Windows native P/Invoke loading or native adapter execution.
- Do not mark Windows native integration as passed until a Windows `sentience_core.dll` is built, packaged, and successfully loaded in the Unity Editor and a Windows player.

## Notes
The Unity host remains responsible for actual movement and action execution. The cognitive layer issues decisions; the host validates and executes them, then reports feedback.
