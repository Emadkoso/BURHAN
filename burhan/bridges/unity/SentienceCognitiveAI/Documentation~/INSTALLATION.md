# Installation

## Prerequisites

- Unity 2021.3 LTS or a compatible later editor.
- A Unity project with Package Manager enabled.
- For the native Existing-NPC NavMesh sample: Linux x86_64 for the native bridge, a compatible Linux runtime, a baked 3D NavMesh, and the compatible Unity AI Navigation package/module.

The package metadata declares:
- `com.unity.modules.tilemap`
- `com.unity.modules.ai`

The NavMesh sample README identifies Unity AI Navigation as a requirement. The repository does not pin an AI Navigation package version for consumers; resolve a compatible version for the target Unity editor in the consuming project.

## Option A — Add from Git URL

In Unity, open **Window → Package Manager**, select **+ → Add package from git URL**, and enter:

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

This URL tracks `main`, which can change. It is suitable for obtaining the current repository package but is not an immutable production pin. No dedicated Unity package release tag is established by this repository state. For reproducible production use, pin to an approved commit after validating the corresponding package revision.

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
4. Import **BURHAN — Existing NPC NavMesh Integration** from the package's Samples section only when qualifying the native bridge on Linux x86_64.
5. Follow the sample README to bake the NavMesh and configure observation/action components.
6. Test in the exact Editor and Player target intended for deployment; do not infer runtime support from a successful build alone.

## Choosing an integration path

### Managed NPCBrain

Create one `NPCBrain` per NPC and call `Step(WorldObservation)` with fresh game observations. The host translates `NPCCommand` into its own validated action execution. This path does not use the native plugin and is the intended managed integration path on Windows x86_64 and Linux x86_64, subject to qualification in the target project.

### Existing NPC + native bridge

Add `SentienceExistingNpcBridge` to an existing NPC and provide components implementing `ISentienceObservationSource` and `ISentienceActionExecutor`. This path requires the packaged Linux x86_64 native adapter. If the native library is unavailable, the cognitive layer is disabled; the bridge does not silently switch to managed-brain movement.

The native binary has passed Linux CI library/C ABI checks. This is not evidence that Unity Linux Editor P/Invoke or Linux Player runtime operation has been qualified. Those runtime checks remain outstanding.

Do not add both paths to one NPC unless the integration is intentionally designed to prevent duplicate decision loops and conflicting execution.

## Platform support boundary

The package includes:
- `Plugins/x86_64/libsentience_core.so` — Linux x86_64 native bridge artifact.

The package does not include a Windows x86_64 native DLL or a macOS native library. Native bridge support on Windows/macOS is not provided by this package version. The managed C# NPCBrain path is separate from this native-library requirement.
