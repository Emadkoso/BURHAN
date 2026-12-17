# SENTIENCE Architecture

**Status:** repository architecture reference. See [Project Status](PROJECT_STATUS.md) for the current evidence baseline.

## ملخص بالعربية

يتكون SENTIENCE من مسارين منفصلين: **NPC Brain** لاتخاذ قرارات محلية وحتمية داخل الألعاب، و**Universal Agent Brain** كطبقة تشغيل وذاكرة وحوكمة حول نموذج لغوي يوفّره التطبيق. لا يحتوي Agent Brain على نموذج لغوي ولا يدربه. يقدم النظام القرار والبيانات؛ وتظل اللعبة مسؤولة عن التحقق من الأفعال وتنفيذها.

## System map

```text
                         SENTIENCE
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

- SENTIENCE proposes an action; it does not own game physics, movement, collision, animation, combat, or permissions.
- The game must report actual execution outcomes. An accepted request is not a completed action.
- AL-MIZAN evaluates supplied evidence/provenance metadata. It does not independently prove that a source or claim is objectively true.
- The C# SemanticMemoryStore is bounded, structured, and in-process. It is not a multilingual vector store, and this store currently has no serialization contract. Do not describe its facts as persistent across process restarts.
- The Python NPCBrain save/load API is separate from the Unity C# semantic-memory implementation. Do not infer that one implementation's persistence behavior applies to the other.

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
  -> SENTIENCE runtime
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
