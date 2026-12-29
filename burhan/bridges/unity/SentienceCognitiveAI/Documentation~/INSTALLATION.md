# Installation

## Prerequisites

- Unity 2021.3 LTS or a compatible later editor.
- A Unity project with Package Manager enabled.
- For the native existing-NPC sample: a supported native plugin for the target OS/architecture, a baked 3D NavMesh, and the compatible Unity AI Navigation package/module.

The package metadata declares:
- `com.unity.modules.tilemap`
- `com.unity.modules.ai`

The NavMesh sample README also identifies AI Navigation as a requirement. Resolve the appropriate package version for the target Unity editor in the consuming project; this repository does not pin an AI Navigation package version for consumers.

## Option A — Add from Git URL

In Unity, open **Window → Package Management → Package Manager**, select **+ → Add package from git URL**, and enter:

```text
https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main
```

Alternatively, add the dependency to `Packages/manifest.json`:

```json
{
  "dependencies": {
    "com.entity8.sentience-cognitive-ai": "https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main"
  }
}
```

This URL tracks `main`, which can change. Do not use it as a reproducible production dependency. For production, use an approved immutable tag or commit after the corresponding package release has been created and verified. No dedicated Unity package release tag is currently declared by this document.

## Option B — Local path

Clone the repository and add a relative path to the package directory in the consuming project's `Packages/manifest.json`:

```json
{
  "dependencies": {
    "com.entity8.sentience-cognitive-ai": "file:../../BURHAN/burhan/bridges/unity/SentienceCognitiveAI"
  }
}
```

The relative path is resolved from the consuming Unity project. Change it to match the actual location of the cloned repository.

## Verify installation

1. Wait for Package Manager dependency resolution.
2. Confirm `BURHAN — Cognitive NPC AI SDK` appears in Package Manager.
3. Check the Console for package compilation errors.
4. Import **BURHAN — Existing NPC NavMesh Integration** from the package's Samples section if you are testing the native bridge.
5. Follow the sample README to bake the NavMesh, configure observation/action components, and assign the native runtime for the target.
6. Test in the exact Editor and player target you intend to ship.

## Choosing an integration path

### Managed NPCBrain

Create one `NPCBrain` per NPC and call `Step(WorldObservation)` with fresh game observations. The host translates `NPCCommand` into its own validated action execution. This path does not use the native plugin.

### Existing NPC + native bridge

Add `SentienceExistingNpcBridge` to an existing NPC and provide components implementing `ISentienceObservationSource` and `ISentienceActionExecutor`. The bridge uses the native adapter. If the native library is unavailable, the cognitive layer is disabled; the bridge does not silently switch to managed-brain movement.

Do not add both paths to one NPC unless the integration is intentionally designed to prevent duplicate decision loops and conflicting execution.

## Platform caveat

At the audited repository revision, the package's Plugins directory contains the Linux x86_64 `libsentience_core.so`. The package-level license also names a Windows DLL, but that DLL was not found in the package directory listing; no macOS native library was listed there either. Consequently, native-bridge support on Windows/macOS must not be advertised until the correct artifacts, importer settings, and target builds are present and tested. The managed C# path is separate from this native-library requirement.