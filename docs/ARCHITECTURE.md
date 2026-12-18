# BURHAN Architecture

**Status:** repository architecture reference. See [Project Status](PROJECT_STATUS.md) for the current evidence baseline.

## ملخص بالعربية

الهدف المعماري طويل الأمد هو **Universal Cognitive Engine** بنواة معرفية مشتركة ومحولات متخصصة. لكن التنفيذ الحالي ما زال يتكون من مسارات تشغيل متميزة: **NPC Brain** لاتخاذ قرارات محلية داخل الألعاب، و**Universal Agent Brain** كطبقة تشغيل وذاكرة وأدوات حول نموذج لغوي يوفّره التطبيق، و**Universal Embodied Adapter** كعقد Observe/Decide/Feedback مستقل لا يستدعي هذين العقلين بعد. لذلك لا نصف المشروع حاليًا بأنه نواة معرفية موحدة مثبتة. لا يحتوي Agent Brain على نموذج لغوي ولا يدربه. يظل المضيف مسؤولًا عن التحقق من الأفعال وتنفيذها. راجع [Universal Cognitive Engine](UNIVERSAL_COGNITIVE_ENGINE.md) لهدف التوحيد ومعايير إثباته.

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
  Python save/   C# bounded    host executes tools       local snapshot
  restore state  semantic facts                         persistence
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
- The C# SemanticMemoryStore is bounded, structured, and in-process. It is not a multilingual vector store, and this store currently has no serialization contract. Do not describe its facts as persistent across process restarts.
- The Python NPCBrain save/load API is separate from the Unity C# semantic-memory implementation. Do not infer that one implementation's persistence behavior applies to the other.
- The Python NPCBrain now exposes the shared schema-driven canonical fact lifecycle (typed entity/slot records, explicit correction with supersession history, exact-slot lookup, and conservative registered text extraction). These facts are stored in TII working state, survive Python episode resets, and are included in Python NPCBrain checkpoints. This does not yet provide parity for Unity C# SemanticMemoryStore, which remains bounded/in-process without a serialization contract.

## 2. Universal Agent Brain

Universal Agent Brain is provider-neutral middleware around a model callable supplied by the host application. It adds TII-backed structured memory and local snapshot persistence, lexical retrieval by default, optional embedding-assisted ranking when the host supplies an embedding callback, an allowlisted bounded tool loop, approval requests by default, runtime budgets, audit records, and tenant/agent/user storage namespacing hooks.

It does **not** contain, train, or replace an LLM. It cannot establish a general improvement in model reasoning without a controlled paired evaluation using the same model and task set. Local file locking is not a distributed transaction system; external side effects cannot be guaranteed exactly-once by the wrapper.

See [Universal Agent Brain guide](UNIVERSAL_AGENT_BRAIN.md) and the [1,000-task evaluation protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md).

## 3. Evidence governance

AL-MIZAN is integrated into the Python NPCBrain evidence-assessment path. It provides explicit decisions (ACCEPT, ABSTAIN, CONFLICT) over caller-supplied evidence records. In the current Python implementation, the `verified` flag is supplied by the caller-side observation classification; `AlMizanGovernance` checks that flag, confidence, supersession, and score margins, but does not itself maintain a source-provenance allowlist or independently prove source truth. The inspected Unity C# NPCBrain path has belief/evidence state and semantic memory, but no equivalent AL-MIZAN governance integration was found. Generated model output must not be silently promoted to verified evidence.

## 4. Integration boundary

```text
Game / host application
  -> observations and authenticated context
  -> BURHAN runtime
  -> proposed decision / tool request
  -> host policy, validation, approval and executor
  -> actual outcome and feedback
```

The host retains authority over game actions, user identity, provider credentials, network access, external tools, and deployment controls.

## 5. Support and validation status

- **Engine integrations:** Unity and Godot bridge/package source is present. Unity Editor/Play Mode completion is owner-reported; independent Editor/Play Mode artifacts and built-player qualification are not recorded here. Godot runtime qualification remains version/platform-specific. See the compatibility matrix for exact evidence boundaries.
- **Native C ABI and portable C# core:** tested by their respective CI checks; those checks are separate from the Unity and Godot runtime integrations.
- **Unreal:** community-maintained source material only; not runtime-verified.
- **Agent Brain:** development preview; no production certification and no broad real-model capability claim.

For exact current CI and component classifications, see [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), and [Known Limitations](KNOWN_LIMITATIONS.md).


## Robotics v1.1 fail-closed navigation and ablation controls

The native BeliefStore treats absent and explicitly UNKNOWN cells as non-traversable. Frontier exploration can move only to a known-free cell adjacent to unknown space; it never emits the unknown neighbor as the movement target. If no known-safe frontier is reachable, the planner waits rather than assuming unknown space is open.

Directly observed hard obstacles are retained in a sparse safety-obstacle cache outside belief consolidation. A direct later observation may clear a dynamic obstacle entry. If the cache reaches its configured capacity, a safety-overflow latch blocks navigation until episode reset. Known hazards are treated as non-traversable when documented damage plus a conservative energy reserve reaches current energy.

The C ABI size is unchanged; two previously reserved config bytes now control independent ablations:
- reserved[0]: disable retained map memory (current observation frame only).
- reserved[1]: disable source-trust claim processing and source calibration.

Python BudgetConfig exposes these as enable_memory and enable_trust. These controls are independent; lite_mode is not an ablation. Disabling map memory does not disable source-trust state.

These controls do not create a complete robot safety controller. The game/robot host still owns sensing, localization, footprint-aware collision checking, braking, emergency stop, and actuation. The v1.1 benchmark is deterministic grid simulation only.
