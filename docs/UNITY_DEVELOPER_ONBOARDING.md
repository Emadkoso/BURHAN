# SENTIENCE Unity Developer Onboarding

**Target:** Unity 2021.3 LTS (the demo project is pinned to 2021.3.45f1).  
**Evidence status:** source-reviewed onboarding only. This guide does not claim that Unity Editor, Edit Mode, Play Mode, or a built player was executed in this environment.

## 1. Open the supplied project

1. Clone the repository.
2. In Unity Hub, add `examples/unity/SentienceDemo/`.
3. Use Unity 2021.3.45f1 or a compatible 2021.3 LTS editor.
4. Let Unity resolve the local UPM dependency declared in `Packages/manifest.json`:
   `file:../../../../sentience/bridges/unity/SentienceCognitiveAI`.
5. Open `Assets/Scenes/SentienceDemo.unity`.

The demo README describes the sample scene and its Edit Mode test entry. Run the tests from **Window → General → Test Runner → EditMode**. Record the exact Unity version and test result; do not treat portable .NET checks as a substitute.

## 2. Attach the cognitive layer to an existing NPC

Keep the game's current movement, animation, physics, navigation, and action-permission systems in place. SENTIENCE proposes decisions; the game-side executor validates and carries them out.

### Import the concrete NavMesh sample

1. Install the SENTIENCE package in a Unity 2021.3 LTS project.
2. Open **Window → Package Manager**, select SENTIENCE, expand **Samples**, and import **SENTIENCE — Existing NPC NavMesh Integration**.
3. Bake a NavMesh and ensure the existing NPC has a `NavMeshAgent`.
4. Add `SentienceExistingNpcBridge` and the sample's `ExistingNpcNavMeshAdapter` to the NPC GameObject.
5. Assign the same `ExistingNpcNavMeshAdapter` component to both the bridge's **Observation Source Component** and **Action Executor Component** fields.
6. Assign the bridge back to the adapter. Set the goal Transform, cell size, vision radius, obstacle layer, and hazard layer.
7. Exclude the NPC's own collider and walkable floor from the obstacle/hazard masks. Align the sample's grid origin to world origin.
8. Run with a compatible native SENTIENCE library available for the current Editor/player OS and architecture.

The sample component implements both `ISentienceObservationSource` and `ISentienceActionExecutor`. It is a concrete, source-level reference adapter; it has not yet been verified in Unity Editor or Play Mode.

### Sample boundaries

- The sample maps world X/Z to grid X/Y and probes a square local neighborhood using 3D physics.
- It supports cardinal movement, Wait, and Interact. Wait/Interact are currently no-op examples.
- It represents one goal and basic blocked/hazard cells. It does not model keys, doors, combat, cover, animation, or arbitrary game-specific actions.
- Physics probing and per-tick cell allocation prioritize clarity over crowd-scale performance.
- Replace the sample observation mapping and executor policy with the target game's own world model and controller contract before commercial deployment.

For a non-NavMesh NPC, implement the same two interfaces around the existing controller. Do not add a second movement authority or bypass game-side validation.

## 3. Runtime contract

The integration boundary is:

```text
Game-owned observations
  -> ISentienceObservationSource
  -> SentienceExistingNpcBridge (observe / decide)
  -> ISentienceActionExecutor (validate / submit)
  -> existing game controller or NavMeshAgent
  -> actual terminal feedback for the decision ID
```

- Return `Accepted` only after the game system accepts the request.
- Report `Completed` only after the game confirms completion.
- Report `Rejected`, `Interrupted`, or `Failed` only when that outcome is true.
- Treat cancellation as a request; do not assume it succeeded until the executor confirms the outcome.
- Ignore duplicate, late, or unknown decision feedback safely.
- Keep all Unity API calls on Unity's owning thread unless a specific integration has been proven thread-safe.

## 4. Native library and fallback

The demo documentation currently identifies a packaged native adapter binary for Linux x86_64 only. Other target platforms need a matching build of `libsentience_core` and their own validation. When the native adapter cannot be loaded, the bridge logs that the cognitive layer is unavailable; the existing NPC should remain under its original game systems.

Do not ship a platform build until native-library loading, architecture compatibility, fallback, and shutdown behavior have been tested on that target.

## 5. Validation checklist

- [ ] Project opens in the declared Unity Editor version without compile errors.
- [ ] Edit Mode tests pass.
- [ ] The pending-decision registry tests pass: reject zero/duplicate IDs, preserve the accepted/cancel-requested lifecycle, require terminal feedback, ignore unknown IDs, return detached snapshots, and clear pending entries on shutdown.
- [ ] Play Mode scene runs and produces stable NPC behavior.
- [ ] Existing NPC retains its original controller and movement when SENTIENCE is disabled.
- [ ] Observation mapping is correct for the game's coordinate system and collision layers.
- [ ] Accepted actions receive one real terminal outcome.
- [ ] Rejection, cancellation, duplicate feedback, late feedback, and executor exceptions are tested.
- [ ] Scene unload and NPC destruction resolve pending actions.
- [ ] Missing or incompatible native library leaves the original NPC functional.
- [ ] A player build is tested on each declared target platform.
- [ ] Performance and memory are measured on named hardware under a reproducible workload.

## 6. Known evidence gaps

The repository now includes six additional EditMode regression tests for the pending-decision lifecycle contract. They are test source, not executed evidence until run inside the declared Unity Editor. The repository's portable .NET Standard checks cover the portable managed/native ABI consumer; they do not compile Unity `MonoBehaviour` scripts, open the Unity project, load a plugin in Editor, or run a scene. The existing-NPC bridge and supplied NavMesh example remain source-level until the checklist above is executed in Unity. The current executor also represents only a small cardinal-movement example, not a production-ready adapter for arbitrary NPC controllers.

## العربية

هذا الدليل يوضح مسار البدء وربط طبقة SENTIENCE بشخصية موجودة مع إبقاء الحركة والتنفيذ والتحقق من الأفعال داخل اللعبة. يجب أن يتطابق مقياس الخلية بين مصدر الملاحظات والمنفذ، وأن تُسند المكونات الثلاثة إلى بعضها بصورة صحيحة. مثال NavMesh محدود بالحركة الاتجاهية الأساسية، وليس منفذًا عامًا لكل أنظمة الألعاب.

**مهم:** لم يُثبت نجاح هذا المسار داخل Unity Editor أو Play Mode بعد. نجاح اختبارات .NET المحمولة لا يثبت تشغيل مشهد Unity. لا تصف التكامل بأنه جاهز للإنتاج قبل إكمال قائمة التحقق أعلاه وتسجيل نتائجها.
