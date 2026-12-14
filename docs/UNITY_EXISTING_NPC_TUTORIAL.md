# Unity Existing-NPC Integration

## ملخص بالعربية

يشرح الدليل ربط ملاحظات NPC موجودة بجسر Unity مع إبقاء الحركة والتنفيذ داخل اللعبة. أكد مالك المشروع تشغيل SENTIENCE فعليًا داخل Unity؛ أما هذا المثال المحدد وسجلات نسخ المحرك فيجب تمييزها عن حالة التكامل العامة.

## Verification classification: RUNTIME INTEGRATION — OWNER-CONFIRMED

The project owner confirms that SENTIENCE has been run inside Unity. This is
the status of the overall integration. The specific Package Manager NavMesh
sample described below has a narrower status: its source is present, but the
repository does not currently attach a reproducible Unity Editor/Play Mode log
for that particular sample. Do not conflate sample-specific evidence with the
owner-confirmed runtime integration.

## Current source entry points

- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Native/SentienceAdapterInterop.cs`
- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Integration/SentienceExecutionContract.cs`
- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Unity/SentienceExistingNpcBridge.cs`
- `sentience/bridges/unity/portable_build_check/Program.cs`

Add `SentienceExistingNpcBridge` to an existing NPC GameObject and assign
components implementing `ISentienceObservationSource` and
`ISentienceActionExecutor`. The bridge does not move the NPC. The assigned
executor must validate requests and delegate them to the NPC's existing
movement or controller system.

A concrete source-level sample now exists at
`sentience/bridges/unity/SentienceCognitiveAI/Samples~/ExistingNpcNavMesh/`.
It provides one component implementing both interfaces for a grid-aligned
top-down `NavMeshAgent` NPC, including observation capture, destination
submission, cancellation, and terminal feedback. Import it through Package
Manager > SENTIENCE > Samples. It is not a universal adapter. Its individual sample-specific execution status
is not independently documented in this repository. No CharacterController adapter is
included.

## Requirements for a game-side executor

The executor must return `Accepted` only after it accepts a request, return an
actual terminal status later using that request's decision ID, and make
cancellation asynchronous where required. `TryCancel` returning `false` is
not proof that an action stopped. The sample stops its NavMeshAgent and reports
`Interrupted` when disabled; full scene-unload and destruction behavior still
requires Unity Play Mode validation.

## Portable checks (not Unity tests)

```sh
dotnet build sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework netstandard2.1
LD_LIBRARY_PATH=sentience/core/native/build dotnet run \
  --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework net11.0
env -u LD_LIBRARY_PATH dotnet run --no-build \
  --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework net11.0 -- --verify-native-fallback
```

These compile/test the portable runtime ABI consumer only. They do not compile
the Unity `MonoBehaviour` bridge, open a Unity project, load the plugin in
Editor, or validate an existing NPC. The project owner's runtime confirmation is recorded at project level; attach
exact Unity version, target platform, and reproducible Editor/Play Mode logs
to this guide when available.


## Existing NPC NavMesh sample

The Package Manager sample is documented in
`sentience/bridges/unity/SentienceCognitiveAI/Samples~/ExistingNpcNavMesh/README.md`.
It requires a baked NavMesh, a `NavMeshAgent`, a goal Transform, aligned grid
coordinates, and obstacle/hazard layer masks. Exclude the NPC's own collider
and walkable floor from those masks. The sample's physics mapping and movement
policy are illustrative; replace them with game-owned perception and action
validation for a real project.
