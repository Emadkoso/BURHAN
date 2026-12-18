# BURHAN Unity Developer Onboarding

**Product identity:** BURHAN (formerly SENTIENCE; Unity package and C# identifiers retain legacy `Sentience` names).  
**Target project:** Unity 2021.3 LTS; the supplied demo project is pinned to Unity 2021.3.45f1.  
**Evidence boundary:** the project owner supplied a Unity 2021.3.45f1 screenshot showing a 15-NPC stress-test run reporting 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains. This demonstrates that particular demo run. The portable .NET checks are separate from Unity Editor, Play Mode, and exported-player tests.

## 1. Open the supplied project

1. Clone the BURHAN repository.
2. In Unity Hub, add `examples/unity/SentienceDemo/`.
3. Use Unity 2021.3.45f1 or a compatible Unity 2021.3 LTS editor.
4. Let Unity resolve the local UPM dependency declared in `Packages/manifest.json`: `file:../../../../sentience/bridges/unity/SentienceCognitiveAI`.
5. Open `Assets/Scenes/SentienceDemo.unity`.
6. Run the project's Edit Mode tests from **Window → General → Test Runner → EditMode** and retain the XML/log output.

The legacy package path is intentional in this release; it does not change the product identity from BURHAN.

## 2. Attach the cognitive layer to an existing NPC

Keep the game's current movement, animation, physics, navigation, and action-permission systems in place. BURHAN proposes decisions; the game-side executor validates and carries them out.

### Import the concrete NavMesh sample

1. Install the Unity package in a Unity 2021.3 LTS project.
2. Open **Window → Package Manager**, select the package (currently carrying the legacy SENTIENCE package identity), expand **Samples**, and import **Existing NPC NavMesh Integration**.
3. Bake a NavMesh and ensure the existing NPC has a `NavMeshAgent`.
4. Add `SentienceExistingNpcBridge` and the sample's `ExistingNpcNavMeshAdapter` to the NPC GameObject.
5. Assign the same adapter component to both the bridge's **Observation Source Component** and **Action Executor Component** fields.
6. Assign the bridge back to the adapter. Set the goal Transform, cell size, vision radius, obstacle layer, and hazard layer.
7. Exclude the NPC's own collider and walkable floor from the obstacle/hazard masks. Align the sample's grid origin to world origin.
8. Ensure the native BURHAN library matching the current Editor/player OS and architecture is available.

The sample implements `ISentienceObservationSource` and `ISentienceActionExecutor`. It is a concrete reference adapter, not a universal adapter for arbitrary games.

### Sample boundaries

- Maps world X/Z to grid X/Y and probes a square local neighborhood using 3D physics.
- Supports cardinal movement, Wait, and Interact.
- Wait and Interact are illustrative no-op examples; a game must supply real handlers.
- Represents one goal and basic blocked/hazard cells. It does not model keys, doors, combat, cover, animation, or arbitrary game-specific actions.
- Physics probing and per-tick cell allocation prioritize clarity over crowd-scale performance.
- Replace the sample observation mapping and executor policy with the target game's own world model and controller contract before deployment.

For a non-NavMesh NPC, implement the same two interfaces around the existing controller. Do not add a second movement authority or bypass game-side validation.

## 3. Runtime contract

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
- Keep Unity API calls on Unity's owning thread unless a specific integration has been proven thread-safe.

## 4. Native library, packaging, and fallback

The repository contains native build and Unity package assembly workflows. Do not infer that every platform is qualified merely because a workflow or build script exists.

The package assembly path is documented in `scripts/unity_package.py`. CI artifacts must be inspected for the exact workflow run, target OS/architecture, binary hash, and package contents before distribution. The checked-in Linux binary has a separate provenance review; do not treat a newly built CI binary as proof of the historical binary's provenance.

For each target, verify:
- the correct native library is packaged and loads in the Editor;
- the same library loads in the exported player;
- architecture and import settings match;
- missing/incompatible library fallback leaves the original NPC under its original controller;
- scene unload, NPC destruction, and shutdown resolve pending decisions safely.

## 5. Validation checklist

- [ ] Clean checkout opens in the declared Unity Editor version without compile errors.
- [ ] Package resolves through the documented UPM method without undocumented source edits.
- [ ] Edit Mode tests pass and full logs/XML are retained.
- [ ] Play Mode demo runs and full Editor logs are retained.
- [ ] Existing NPC retains its original controller when BURHAN is disabled or unavailable.
- [ ] Observation mapping matches the game's coordinate system and collision layers.
- [ ] Accepted actions receive one truthful terminal outcome.
- [ ] Rejection, cancellation, duplicate feedback, late feedback, and executor exceptions are tested.
- [ ] Scene unload and NPC destruction resolve pending actions.
- [ ] Native library loads and fallback works on every declared target.
- [ ] An exported player is built and run on every declared target.
- [ ] Performance and memory are measured on named hardware with workload, NPC count, tick cadence, warm-up, sample count, and latency percentiles recorded.
- [ ] Release package includes source commit, binary hashes, toolchain details, dependency inventory/SBOM, and license notices.

## 6. Evidence classification

- **Demo demonstrated:** owner-provided Unity 2021.3.45f1 screenshot, 15-NPC scenario.
- **Portable C# validated:** CI lifecycle/snapshot tests; not Unity engine tests.
- **Engine-qualified:** only after the Editor, Play Mode, native loading, and exported-player checks above pass with retained artifacts.
- **Production-ready:** only for the exact declared engine/version/OS/architecture matrix after all qualification and release-integrity gates pass.

## العربية

هذا الدليل يشرح تشغيل مشروع Unity التجريبي وربط طبقة BURHAN بشخصية موجودة، مع إبقاء الحركة والتنفيذ والتحقق من الأفعال داخل اللعبة. أسماء الحزمة والواجهات القديمة التي تحتوي على SENTIENCE ما زالت مستخدمة في بعض المسارات لأسباب توافقية.

الصورة المقدمة تثبت تشغيل سيناريو تجريبي على Unity 2021.3.45f1 مع 15 شخصية ونتائج ظاهرة على الشاشة. لكنها لا تثبت وحدها نجاح تثبيت نظيف أو اختبارات Edit Mode وPlay Mode أو بناء لعبة مستقلة على جميع المنصات. لا تصف التكامل بأنه معتمد إنتاجياً قبل تسجيل نتائج قائمة التحقق أعلاه.
