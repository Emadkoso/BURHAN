# BURHAN Unity Existing-NPC Integration

BURHAN was previously named SENTIENCE. Legacy Unity package, C# interface, and source-path identifiers still use `Sentience`.

## ملخص بالعربية

يشرح الدليل ربط ملاحظات NPC موجودة بجسر Unity مع إبقاء الحركة والتنفيذ والتحقق من الأفعال داخل اللعبة. توجد حزمة وجسر وعينة NavMesh واختبارات C# محمولة. كما قدّم مالك المشروع صورة تشغيل Unity 2021.3.45f1 لاختبار 15 شخصية؛ هذه صورة تشغيل لسيناريو محدد وليست اعتماداً إنتاجياً شاملاً.

## Runtime evidence boundary

The owner-provided Unity 2021.3.45f1 screenshot reports 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains. The repository also contains a Unity package, bridge, NavMesh sample, and portable C# checks. Portable checks do not compile or run the full Unity Editor/Play Mode integration. Clean Editor, Play Mode, native loading/fallback, and exported-player evidence must be retained for each declared target.

## Current source entry points

- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Native/SentienceAdapterInterop.cs`
- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Integration/SentienceExecutionContract.cs`
- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Unity/SentienceExistingNpcBridge.cs`
- `sentience/bridges/unity/portable_build_check/Program.cs`
- `sentience/bridges/unity/SentienceCognitiveAI/Samples~/ExistingNpcNavMesh/`

## Integration boundary

```text
Game-owned observations
  -> ISentienceObservationSource
  -> SentienceExistingNpcBridge (observe / decide)
  -> ISentienceActionExecutor (validate / submit)
  -> existing game controller or NavMeshAgent
  -> actual terminal feedback for the decision ID
```

The bridge does not move the NPC. The assigned executor must validate requests and delegate them to the NPC's existing movement or controller system.

The sample component implements both `ISentienceObservationSource` and `ISentienceActionExecutor`. It is a concrete reference adapter for a grid-aligned top-down `NavMeshAgent` NPC, not a universal adapter. It supports cardinal movement, Wait, and Interact; Wait/Interact are illustrative no-op examples. It does not model arbitrary game mechanics.

## Requirements for a game-side executor

- Return `Accepted` only after the game system accepts a request.
- Report `Completed` only after the game confirms completion.
- Report `Rejected`, `Interrupted`, or `Failed` only when that outcome is true.
- Treat cancellation as a request; do not assume it succeeded until the executor confirms the outcome.
- Ignore duplicate, late, or unknown decision feedback safely.
- Keep Unity API calls on Unity's owning thread unless a specific integration has been proven thread-safe.

## Portable checks (not Unity tests)

```sh
dotnet build sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework netstandard2.1

dotnet run \
  --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework net11.0

env -u LD_LIBRARY_PATH dotnet run --no-build \
  --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework net11.0 -- --verify-native-fallback
```

These commands validate the portable managed/native ABI consumer. They do not compile the Unity MonoBehaviour bridge, open a Unity project, load the plugin in Editor, execute Play Mode, or validate an exported player.

## Native library and packaging

The native core and package assembler have CI workflows. Check the exact workflow run and artifact before claiming a platform is supported. Verify binary architecture, Unity import settings, Editor load, exported-player load, and fallback independently. The checked-in Linux binary has a separate provenance review; a fresh CI build does not retroactively prove the provenance of the tracked binary.

## Unity qualification checklist

- [ ] Clean project opens in Unity 2021.3.45f1 without compile errors.
- [ ] Package resolves through the documented UPM path.
- [ ] Edit Mode tests pass with retained XML/log output.
- [ ] Play Mode scene runs with retained Editor logs.
- [ ] Existing NPC remains controlled by its original game systems when the bridge is unavailable.
- [ ] Observation mapping and collision masks match the host game.
- [ ] All terminal feedback, cancellation, duplicate/late feedback, and executor exceptions are exercised.
- [ ] Scene unload and NPC destruction resolve pending decisions.
- [ ] Native library loading and fallback pass on each declared target.
- [ ] Exported player is built and run on each declared target.
- [ ] Performance and memory measurements include hardware, workload, NPC count, tick cadence, sample count, and percentiles.

Do not describe the integration as production-qualified until the checklist is closed for an explicit Unity version, OS, and architecture matrix.

## Existing NPC NavMesh sample

The Package Manager sample is documented in `sentience/bridges/unity/SentienceCognitiveAI/Samples~/ExistingNpcNavMesh/README.md`. It requires a baked NavMesh, a `NavMeshAgent`, a goal Transform, aligned grid coordinates, and obstacle/hazard layer masks. Exclude the NPC's own collider and walkable floor from those masks. The sample's physics mapping and movement policy are illustrative; replace them with game-owned perception and action validation for a real project.
