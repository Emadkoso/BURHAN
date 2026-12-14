# SENTIENCE Production Integration Guide

## ملخص بالعربية

يوضح الدليل حدود استخدام المحول بأمان مع NPC موجود: اللعبة تتحقق من الأفعال وتنفيذها وتبلغ عن نتائجها الفعلية. أكد مالك المشروع التشغيل الفعلي لـSENTIENCE داخل Unity وGodot؛ أما توثيق إصدارات المحركات وسجلات إعادة الاختبار في المستودع فما زال مطلوبًا.

## Status

The project owner confirms that SENTIENCE has been run inside both Unity and
Godot. The repository therefore records both as **runtime integrations
(owner-confirmed)**, not as source-only or demo-only artifacts. The exact engine
versions, target platforms, and reproducible run logs are not yet attached to
this evidence record, so the status is not an independent certification of
every supported version or project configuration. Unreal remains
community-maintained source material without runtime verification.

| Integration | Current evidence | Classification |
|---|---|---|
| Native C ABI | External C consumer, lifecycle tests, ASan/LSan command | RUNTIME TESTED |
| Unity engine integration | Project owner confirms actual operation inside Unity; portable managed ABI checks are additional CI evidence | RUNTIME INTEGRATION — OWNER-CONFIRMED |
| Godot engine integration | Project owner confirms actual operation inside Godot; exact engine version and run logs are not yet attached | RUNTIME INTEGRATION — OWNER-CONFIRMED |
| Unreal component (community) | Source inspection only; no runtime verification | COMMUNITY SOURCE ONLY |

These are evidence classifications, not claims about intended capability.
Do not treat passing native or .NET tests as engine validation.

## Integration boundary

```text
Existing NPC / game observations
    -> game-owned observation mapping
    -> SENTIENCE Observe -> Decide
    -> game-owned action validation and executor
    -> actual execution feedback for the decision ID
```

SENTIENCE proposes cognitive decisions. The game must continue to own action
permission, navigation, movement, collision, physics, combat, and animation.
The adapter must not report `COMPLETED` for an accepted request; report it only
after the game confirms the action actually completed.

ABI v1 understands grid cells, position, energy, goal and key state, last
action event, damage, and a decision-causation ID. It does not interpret
arbitrary entity perception, dialogue, continuous-world geometry, engine
threats, or arbitrary action sets. Keep unmapped fields in game code.

## Safe adoption sequence

1. Keep the existing NPC and its original controller operational.
2. Implement an observation source using data the game already owns.
3. Implement an executor that validates SENTIENCE requests and calls the
   existing action system; do not make SENTIENCE responsible for movement.
4. Report `ACCEPTED` only after request acceptance and report one actual
   terminal outcome (`REJECTED`, `COMPLETED`, `INTERRUPTED`, or `FAILED`).
5. Test cancellation, duplicate and late feedback, shutdown, and native
   library absence before enabling the adapter in a production build.
6. Disable or remove SENTIENCE and confirm the original NPC still operates.

The project owner confirms runtime operation of the Unity and Godot integrations.
That owner-confirmed status should not be confused with validation of every
example scene, target platform, lifecycle edge case, or release configuration.
See the [Unity](UNITY_EXISTING_NPC_TUTORIAL.md),
[Unreal](community/UNREAL_EXISTING_NPC_TUTORIAL.md), and
[Godot](community/GODOT_EXISTING_NPC_TUTORIAL.md) implementation notes.

## Resource and threading rules

- One opaque adapter handle belongs to one NPC. Do not share a handle between
  NPCs.
- C ABI input pointers are borrowed for the duration of a call; caller output
  buffers are caller-owned.
- Serialize calls made against the same handle. Independent handles can be
  used independently; the API does not provide same-handle internal locking.
- Marshal engine callbacks to the engine's owning thread unless an engine
  integration explicitly proves otherwise.
- A cancellation request means only that cancellation was requested. Wait for
  the executor's actual terminal outcome.
- At shutdown, the game executor must resolve or explicitly account for
  pending actions. The Unity bridge exposes a pending-decision registry and
  `DetachCognitiveLayer()` to mark unresolved decisions interrupted before
  closing the native handle. Engine runtimes still require executor-specific
  destruction and late-feedback validation.

For exact ABI layouts and status values, see
[ABI and Lifecycle Reference](ABI_LIFECYCLE_REFERENCE.md).

## Build and validation

Portable native validation:

```sh
make -C sentience/core/native test test-asan
```

Portable managed wrapper validation:

```sh
dotnet build sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework netstandard2.1
LD_LIBRARY_PATH=sentience/core/native/build dotnet run \
  --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj \
  --framework net11.0
```

These commands do not build Unity scripts or execute a game scene. Engine
builds, test scenes, plugin loading, action feedback, fallback, and preserved
NPC behavior require their actual engine toolchains.

## Release gate

The Unity and Godot integrations are recorded as runtime-operational based on
the project owner's confirmation. Do not infer that this alone completes
production release qualification: attach exact engine versions, reproducible
build/runtime logs, existing-NPC coverage, shutdown/fallback results, and
performance measurements for each release target.
Current performance data is intentionally marked unmeasured in the
[Performance Report](PERFORMANCE_SCALABILITY_REPORT.md).
