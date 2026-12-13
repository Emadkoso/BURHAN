# Known Limitations and Compatibility Matrix

**Current evidence baseline:** [Project Status](PROJECT_STATUS.md), main commit `21535e6`, CI [run #239](https://github.com/Emadkoso/Npc-brain-/actions/runs/49159843601).

## ملخص بالعربية

يوضح هذا المستند حدود التحقق والقيود المعروفة. النواة الأصلية واختبارات الواجهة المحمولة لا تثبت عمل محرك لعبة؛ Unity هو الدعم الرسمي الوحيد، وUnreal وGodot مجتمعيان ومصدريان فقط.

## Classification

| Integration | Source exists | Build evidence | Runtime evidence | Existing-NPC evidence | Classification |
|---|---:|---:|---:|---:|---|
| Native adapter | Yes | Native C++ shared library and C consumer checks | Native test process only | Not applicable | RUNTIME TESTED |
| Unity portable C# core | Yes | Portable .NET core CI succeeded in run #239 | No Unity Editor / Play Mode evidence | No | PORTABLE BUILD/TEST ONLY |
| Unity game integration | Yes | Unity bridge source exists | No current verified game-scene run | No | NOT RUNTIME-VERIFIED |
| Unreal Engine 5 | Yes | No Unreal build | No | No | SOURCE ONLY |
| Godot 4 demo | Yes | GDExtension build not independently verified | Owner reports successful demo execution; not independently reproduced | No existing-NPC integration evidence | OWNER-REPORTED DEMO RUNTIME; INTEGRATION UNVERIFIED |

## Compatibility limitations

- Unity bridge scripts have not been compiled by Unity Editor. The packaged
  native library is Linux x86_64 only.
- No concrete Unity observation source or action executor is supplied.
- UnrealBuildTool/UHT have not validated the plugin. A concrete Unreal
  executor and observation source are absent. The native path now checks both
  the repository-relative layout and `Source/ThirdParty/sentience`, but this
  fallback is not UBT-validated.
- The project owner reports that the Godot 4 demo runs and supplied screenshots showing three agents reaching their targets; distinct routes were also reported by the owner. This is not an independent reproduction or proof of production integration. The Godot GDExtension/GDScript build remains unverified. The current bridge is typed for
  `Node2D`; a `Node3D` / `CharacterBody3D` integration path is absent.
- ABI v1 processes grid and scalar fields only; it is not universal perception
  for entities, dialogue, continuous geometry, or arbitrary action schemas.
- Same-handle ABI calls must be serialized externally.
- Engine bridges do not yet provide a verified pending-action drain protocol
  at NPC destruction or scene unload. A cancellation request is not proof of
  cancellation, and unresolved actions remain a lifecycle risk.
- No Phase 3 crowd, latency, memory, or managed-versus-native benchmarks have
  been collected.
- CI run #239 succeeded for the Python matrix, distribution, archive-install, and portable C# core jobs. Its semantic-memory-holdout job was skipped; it is not a passing holdout result.
- A successful CI run does not establish production readiness or Unity Editor / Play Mode validation.

Passing native or portable managed tests does not upgrade an engine's
classification. See the [production guide](PRODUCTION_INTEGRATION.md) and
[performance report](PERFORMANCE_SCALABILITY_REPORT.md).
Unity remains the only officially supported engine. Unreal is source-only. Godot has owner-reported demo runtime evidence, but its reusable engine integration and GDExtension build remain unverified.


## Additional runtime and persistence boundaries

- The C# `SemanticMemoryStore` contains bounded structured facts in process memory (default capacity 10,000). The inspected implementation has no serializer/restore contract, so these facts must not be represented as persistent across process restarts.
- Python `NPCBrain.to_dict()/from_dict()` is a separate persistence path and does not imply persistence for the Unity C# store.
- Universal Agent Brain's local TII snapshot persistence is distinct from NPC semantic memory. File locking is not a distributed transaction or distributed lock.
- The host application must authenticate users and enforce tenant authorization. Storage namespacing alone is not an authorization boundary.
- AL-MIZAN evaluates supplied evidence and provenance metadata; it does not independently verify objective truth.
- The Agent Brain offline deterministic suite does not establish live-model quality. Broad paired, held-out evaluation remains outstanding.
- The Agent runtime wraps a host-supplied model callable; it is not a standalone language model and is not production-certified.

See [Project Status](PROJECT_STATUS.md) for the canonical validation baseline and [Architecture](ARCHITECTURE.md) for system boundaries.

- Some source files retain historical Apache-2.0 and legacy copyright headers. Their ownership and current licensing scope require a file-by-file audit; do not rewrite notices or claim uniform dual licensing without that review.
