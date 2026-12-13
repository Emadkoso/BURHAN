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

Keep the game's current movement, animation, physics, navigation, and action-permission systems in place. SENTIENCE proposes decisions; it must not become the authority that directly moves or authorizes the NPC.

On the existing NPC GameObject:

1. Keep its existing controller and, if applicable, its `NavMeshAgent`.
2. Add `SentienceExistingNpcObservationSource`.
3. Add `SentienceExistingNpcNavMeshExecutor` only if the NPC uses a compatible `NavMeshAgent`.
4. Add `SentienceExistingNpcBridge`.
5. Assign the observation-source component and executor component to the matching fields on the bridge.
6. Assign the same bridge instance to the executor's `bridge` field.
7. Assign a `SentienceConfig` asset if the project uses one; otherwise the bridge uses its default native configuration.
8. Configure the observation source and executor fields below, then verify the NPC still works with the cognitive bridge disabled.

### Observation source fields

- `goalTransform`: optional world-space goal.
- `maxEnergy` and `currentEnergy`: game-owned energy values.
- `visionRadius`: radius of the sampled grid around the NPC.
- `worldUnitsPerGridCell`: world distance represented by one grid cell; keep it positive and consistent with the executor.
- `blockedLayers`: layers treated as blocked by the sample's `Physics.CheckSphere` query.

The sample maps world X/Z to grid X/Y and samples a square neighborhood. It is a starter mapping, not a general perception system. Adapt it to the game's own world model, obstacles, goals, and energy rules before relying on it.

### NavMesh executor fields

- `bridge`: the same `SentienceExistingNpcBridge` component.
- `worldUnitsPerGridCell`: must match the observation source.
- `completionDistance`: distance at which the sample reports a movement request completed.

The supplied executor supports the four cardinal movement actions plus Wait and Interact. It does not implement arbitrary game actions, combat, animation, or a general action vocabulary. Replace or extend it through the `ISentienceActionExecutor` contract for a real game.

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

The repository's portable .NET Standard checks cover the portable managed/native ABI consumer; they do not compile Unity `MonoBehaviour` scripts, open the Unity project, load a plugin in Editor, or run a scene. The existing-NPC bridge and supplied NavMesh example remain source-level until the checklist above is executed in Unity. The current executor also represents only a small cardinal-movement example, not a production-ready adapter for arbitrary NPC controllers.

## العربية

هذا الدليل يوضح مسار البدء وربط طبقة SENTIENCE بشخصية موجودة مع إبقاء الحركة والتنفيذ والتحقق من الأفعال داخل اللعبة. يجب أن يتطابق مقياس الخلية بين مصدر الملاحظات والمنفذ، وأن تُسند المكونات الثلاثة إلى بعضها بصورة صحيحة. مثال NavMesh محدود بالحركة الاتجاهية الأساسية، وليس منفذًا عامًا لكل أنظمة الألعاب.

**مهم:** لم يُثبت نجاح هذا المسار داخل Unity Editor أو Play Mode بعد. نجاح اختبارات .NET المحمولة لا يثبت تشغيل مشهد Unity. لا تصف التكامل بأنه جاهز للإنتاج قبل إكمال قائمة التحقق أعلاه وتسجيل نتائجها.
