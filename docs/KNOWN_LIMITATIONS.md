# Known Limitations and Compatibility

**Current evidence baseline:** see [Project Status](PROJECT_STATUS.md), based on main commit 21535e6 and CI [run #239](https://github.com/Emadkoso/Npc-brain-/actions/runs/49159843601).

## ملخص بالعربية

نجاح CI الحالي يؤكد نجاح اختبارات Python والبناء المحمول المحددة فقط. لا يثبت تشغيل Unity داخل المحرر، ولا اعتماد تكاملات Unreal/Godot، ولا تحسن Agent Brain مع نموذج لغوي حقيقي. ذاكرة NPC الدلالية في C# محدودة وداخل العملية ولا تملك حاليًا عقد حفظ واستعادة.

## Integration evidence

| Integration | Source exists | Build / test evidence | Engine runtime evidence | Classification |
|---|---:|---|---:|---|
| Native C++17 core and C ABI | Yes | Native C consumer and lifecycle tests are maintained in the repository; see native test instructions | Native test process only | Native runtime tested |
| Python SDK | Yes | Python 3.9–3.12 CI jobs succeeded in run #239 | Python runtime tests | CI tested |
| Unity portable C# core | Yes | Portable .NET core job succeeded in run #239 | No Unity Editor / Play Mode evidence | Portable build/test only |
| Unity game integration | Yes | Unity project and bridge source exist | No current verified game-scene run | Not runtime-verified |
| Unreal Engine 5 | Community source | No current UnrealBuildTool/UHT evidence | No | Community source only |
| Godot 4 | Community source | No current GDExtension runtime evidence | No | Community source only |

Passing native or portable managed tests does not upgrade an engine's classification. Unity is the only officially supported engine target; the Unity runtime itself remains unverified. Unreal and Godot are not officially supported.

## Runtime and persistence boundaries

- The C# SemanticMemoryStore holds bounded structured facts in process memory (default capacity 10,000). The inspected store has no serializer or restore contract; its facts must not be described as surviving process restarts.
- The Python NPCBrain exposes a separate to_dict()/from_dict() save/load API. That does not imply the same behavior for the Unity C# implementation.
- Universal Agent Brain persists its TII/runtime snapshot locally, subject to the documented file-lock and storage limitations. This is not a distributed database or distributed lock.
- Arbitrary external tool side effects cannot be guaranteed exactly-once by the Agent wrapper. A crash after an external side effect may leave an indeterminate outcome.
- Tenant/user isolation depends on the host deriving identifiers from authenticated principals and enforcing authorization. Storage namespacing alone is not authentication or authorization.
- AL-MIZAN evaluates supplied provenance and evidence metadata; it is not an independent source of objective truth.

## Scope limitations

- NPC decision logic is structured and deterministic; it is not a general natural-language understanding system.
- Deception handling is limited to structured sign claims and source evidence, not unrestricted dialogue interpretation.
- ABI v1 is a grid/scalar contract, not a universal perception or arbitrary action schema.
- Same-handle native ABI calls must be serialized by the caller.
- Unity observation mapping, action execution, scene teardown, and real game behavior require validation in the target Unity project.
- No production certification is claimed for either runtime.

## Historical benchmark interpretation

Performance and task-completion figures in repository reports are historical measurements tied to specific commits, hardware, seeds, maps, and harnesses. They are not guarantees for a user's game. See [Performance and Scalability Report](PERFORMANCE_SCALABILITY_REPORT.md) and the [Agent Brain evaluation protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md).

## Current CI note

CI run #239 completed successfully, but its semantic-memory-holdout job was skipped. Do not count it as a passed holdout evaluation. A CI pass also does not establish Unity Editor validation or production readiness.
