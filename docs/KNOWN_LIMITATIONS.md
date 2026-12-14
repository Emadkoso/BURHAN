# Known Limitations and Compatibility Matrix

**Current evidence baseline:** [Project Status](PROJECT_STATUS.md). Engine integration status includes owner-confirmed Unity and Godot runtime operation.

## ملخص بالعربية

يوضح هذا المستند حدود التحقق والقيود المعروفة. أكد مالك المشروع التشغيل الفعلي لـSENTIENCE داخل Unity وGodot؛ وتظل تفاصيل الإصدارات والمنصات وسجلات التشغيل بحاجة إلى إرفاقها للتدقيق المستقل. Unreal ما زال مصدريًا فقط.

## Classification

| Integration | Source exists | Build evidence | Runtime evidence | Existing-NPC evidence | Classification |
|---|---:|---:|---:|---:|---|
| Native adapter | Yes | Native C++ shared library and C consumer checks | Native test process only | Not applicable | RUNTIME TESTED |
| Unity integration | Yes | Portable C# CI plus owner-confirmed engine integration | Owner confirms actual Unity runtime operation | Owner confirms integration use; detailed scene/log evidence not attached here | RUNTIME INTEGRATION — OWNER-CONFIRMED |
| Godot integration | Yes | Godot bridge source plus owner-confirmed engine integration | Owner confirms actual Godot runtime operation | Owner confirms integration use; exact Godot version/logs not attached here | RUNTIME INTEGRATION — OWNER-CONFIRMED |
| Unreal Engine 5 | Yes | No Unreal build | No | No | SOURCE ONLY |

## Compatibility limitations

- The owner-confirmed Unity integration status is broader than the evidence for the specific Package Manager NavMesh sample; do not assume every sample, platform, or Unity version has been validated. The packaged native library is Linux x86_64 only.
- The owner-confirmed Godot integration status does not establish every Godot version or 2D/3D node path. The documented bridge is typed for `Node2D`; a `Node3D` / `CharacterBody3D` integration path is not established by the current source guide.
- UnrealBuildTool/UHT have not validated the plugin. A concrete Unreal executor and observation source are absent. The native path now checks both the repository-relative layout and `Source/ThirdParty/sentience`, but this fallback is not UBT-validated.
- ABI v1 processes grid and scalar fields only; it is not universal perception
  for entities, dialogue, continuous geometry, or arbitrary action schemas.
- Same-handle ABI calls must be serialized externally.
- Engine bridges do not yet provide a verified pending-action drain protocol
  at NPC destruction or scene unload. A cancellation request is not proof of
  cancellation, and unresolved actions remain a lifecycle risk.
- No Phase 3 crowd, latency, memory, or managed-versus-native benchmarks have
  been collected.
- Main CI and PR CI validate only their named automated jobs; the semantic-memory diagnostic is not a blind holdout.
- The owner-confirmed Unity and Godot runtime status is recorded separately from CI results. Exact engine versions, target platforms, and reproducible run artifacts should be added to the evidence bundle.
- A successful CI run does not, by itself, establish full commercial release readiness.

Passing native or portable managed tests does not upgrade an engine's
classification. See the [production guide](PRODUCTION_INTEGRATION.md) and
[performance report](PERFORMANCE_SCALABILITY_REPORT.md).
Unity and Godot are recorded as owner-confirmed runtime integrations. Unreal remains community source-only and has no runtime verification.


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
