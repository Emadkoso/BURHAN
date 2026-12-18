# BURHAN Architecture

**Status:** repository architecture reference. See [Project Status](PROJECT_STATUS.md) for the current evidence baseline. BURHAN was previously named SENTIENCE; legacy package and source identifiers may remain.

## ملخص بالعربية

الهدف المعماري طويل الأمد هو **Universal Cognitive Engine** بنواة معرفية مشتركة ومحولات متخصصة. لكن التنفيذ الحالي يتكون من مسارات تشغيل متميزة: **NPC Brain** لاتخاذ قرارات محلية داخل الألعاب، و**Universal Agent Brain** كطبقة تشغيل وذاكرة وأدوات حول نموذج لغوي يوفّره التطبيق، و**Universal Embodied Adapter** كعقد Observe/Decide/Feedback مستقل لا يستدعي هذين العقلين بعد. لذلك لا نصف المشروع حالياً بأنه نواة معرفية موحدة مثبتة. لا يحتوي Agent Brain على نموذج لغوي ولا يدربه. يظل المضيف مسؤولاً عن التحقق من الأفعال وتنفيذها.

## System map

```text
                         BURHAN
                             |
              +--------------+--------------+
              |                             |
         NPC Brain                    Universal Agent Brain
      local / deterministic          model-provided / hosted
              |                             |
      +-------+--------+             +------+----------------+
      |                |             |                       |
  Python runtime   Native C++17   Model adapter          TII memory
  NPCBrain         core + C ABI   supplied by host       + retrieval
      |                |             |                       |
  Beliefs / TII    C# portable   Tool allowlist          Tool approvals
  AL-MIZAN audit   core / Unity  + bounded loop          + audit records
      |                |             |                       |
  Python save/   C# snapshot   host executes tools       local snapshot
  restore state  contract      and validates actions     persistence
      |                |             |                       |
      +-------+--------+             +-----------+-----------+
              |                                  |
       NPCCommand / decision                Agent response /
       + evidence metadata                  tool outcome records
              |                                  |
       Game-owned executor                 Host-owned application
       validates and acts                  handles identity/provider
```

## 1. NPC Brain

NPC Brain is the local game-AI path. Python and native C++17 implementations process structured observations and produce decisions. The Unity-facing C# core contains belief, navigation, homeostasis, prediction, self-model, anti-stuck, meta-monitoring, and structured semantic-memory components.

Typical decision flow:

```text
World observation
  -> input validation and belief/evidence update
  -> state interpretation and bounded planning
  -> decision and diagnostic metadata
  -> game-side validation and execution
  -> actual outcome feedback
```

Important boundaries:

- BURHAN proposes an action; it does not own game physics, movement, collision, animation, combat, or permissions.
- The game must report actual execution outcomes. An accepted request is not a completed action.
- AL-MIZAN evaluates supplied evidence/provenance metadata. It does not independently prove that a source or claim is objectively true.
- The C# `SemanticMemoryStore` maintains bounded structured facts and exposes versioned snapshot DTOs through `CaptureSnapshot()` / `FromSnapshot()`. The host game owns durable I/O, storage, encryption, and save timing. The snapshot API does not itself provide an application save service.
- The Python NPCBrain save/load API is a separate implementation path. Do not infer that Python persistence behavior automatically applies to Unity or Godot.
- The Python NPCBrain exposes a schema-driven canonical fact lifecycle (typed entity/slot records, explicit correction with supersession history, exact-slot lookup, and conservative registered text extraction). Facts are stored in TII working state, survive Python episode resets, and are included in Python NPCBrain checkpoints. This is not proof of parity across every engine bridge.

## 2. Universal Agent Brain

Universal Agent Brain is provider-neutral middleware around a model callable supplied by the host application. It adds TII-backed structured memory and local snapshot persistence, lexical retrieval by default, optional embedding-assisted ranking when the host supplies an embedding callback, an allowlisted bounded tool loop, approval requests by default, runtime budgets, audit records, and tenant/agent/user storage namespacing hooks.

It does **not** contain, train, or replace an LLM. It cannot establish a general improvement in model reasoning without a controlled paired evaluation using the same model and task set. Local file locking is not a distributed transaction system; external side effects cannot be guaranteed exactly-once by the wrapper.

## 3. AL-MIZAN evidence assessment

AL-MIZAN evaluates supplied evidence and provenance metadata under configured policy. It is not an autonomous source-authentication system or universal truth oracle. Its implementation and coverage differ by runtime path; do not assume every Unity, Godot, and Agent Brain integration applies identical gates.

## 4. Engine adapters

### Unity

A Unity package, runtime bridge, existing-NPC NavMesh sample, portable C# checks, and versioned semantic-memory snapshot contract are present. The owner supplied a Unity 2021.3.45f1 screenshot reporting a 15-NPC demo run with 15/15 goals, 15/15 keys, and zero failures. This is owner-provided evidence for that run. Clean Editor/Play Mode, native load/fallback, and exported-player qualification must be recorded for the exact release target.

### Godot

A GDExtension and GDScript bridge are present, and the owner supplied a screenshot of a running Godot 4 three-NPC demo. The documented typed bridge is 2D-oriented (`Node2D` / `CharacterBody2D`). A typed `Node3D` / `CharacterBody3D` integration is not established.

### Unreal

Community source/tutorial material exists. It is not evidence of a compiled or runtime-qualified Unreal integration.

## 5. Evidence levels

Keep these states separate:
- source implemented;
- portable or unit tests passed;
- CI build/test passed on an exact commit;
- owner-demonstrated runtime sample;
- engine-qualified for an explicit version/platform matrix;
- production-ready for an explicitly declared scope after technical, distribution, support, and rights gates close.

See [Compatibility Matrix](COMPATIBILITY_MATRIX.md), [Known Limitations](KNOWN_LIMITATIONS.md), and [Production Integration](PRODUCTION_INTEGRATION.md).
