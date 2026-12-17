# Limitations & Honest Scope (v1.5.1-rc.1)

**Evidence baseline:** see [Project Status](PROJECT_STATUS.md). Performance figures in this report are historical measurements tied to the named harness and hardware; they are not current release guarantees.

## ملخص بالعربية

يوضح هذا المستند حدود الأداء والتحقق والتكاملات المتاحة، ويميّز بين القياسات المختبرية والضمانات العملية. لا يوجد تحقق من تشغيل Unity أو محركات المجتمع في بيئة الاختبار هذه.

1. **Python Marshaling Overhead vs. Native C++ Core**:
   - In the latest local `v12_native_benchmark` run, 1,000 NPCs measured **1,969 FPS** for full native steps and **4,280 FPS** for cached-fast calls. Python-to-C++ end-to-end results were **126–156 FPS** at 1,000 NPCs and **52.99 FPS** at 2,000 NPCs. Cached-fast skips full cognition only when the observation still supports a valid continuation; these are benchmark measurements, not cross-machine guarantees.
   - The AAA moving-crowd harness measured **366–392 frames/s** for 1,000 NPCs, with sparse observations. Real games should benchmark their own observation size, map complexity, and target hardware.
   - The full game-style Python benchmark measured **32.8 FPS** for 200 NPCs over 50 ticks (`p50=0.085 ms`, `p99=0.170 ms`). The Python-only scalability suite uses `tracemalloc` and measured **1.77 FPS** at 1,000 NPCs. Production crowd workloads should use the native core directly and validate on target hardware.
2. **ResourcePressure Scenario and Hazard Handling**:
   - Fixed native planning to invalidate cached routes when newly observed hazards or overlays change route costs, use observed lethal-damage levels in hazard avoidance, and prioritize known energy caches at low energy.
   - The deterministic `ResourcePressure` scenario now completes **30/30 seeds (100%)**. Its map generator now preserves the designed safe crossing cells; the previous `33.3%` figure included seeds where random walls unintentionally sealed the only non-lethal crossing, so the two results are not directly comparable.
3. **Engine-Level Compilation Pending**:
   - The portable C# cognitive core and native ABI bindings compile against `.NET Standard 2.1` with zero warnings; C# smoke checks for cache diversion and hazard replanning pass. Unity Editor/Play Mode and the Unity-specific `MonoBehaviour` scripts remain unverified because Unity is unavailable here. Unreal Engine 5 (`SentienceUE5`) and Godot 4 (`SentienceGDExtension`) are community-maintained, source-level only, and have no runtime verification; they are not officially supported. C ABI struct byte sizes (`32B` / `24B` / `48B` / `40B`) were verified programmatically.
4. **Structured Signs Only**: Deception detection works strictly on structured `SignClaim(kind, x, y)` perceptions, not natural-language dialogue.
5. **Operational Telemetry Only**: `stress`, `confidence`, `uncertainty`, `meta_awareness`, and `self_model` are strictly engineering control/telemetry variables, not claims of subjective experience.
6. **License**: The SDK is dual-licensed (`AGPL-3.0-or-later` in `LICENSE-AGPL-3.0.txt` OR `SENTIENCE Commercial License` in `LICENSE-COMMERCIAL.md`; see `LICENSE`). Prior commits were under Apache-2.0, and historical commercial terms are archived in `archive/LICENSE_COMMERCIAL.txt`.


## TII / NPCBrain Schema v3 compatibility

- `NPCBrain` and `TIIEngine` require an explicit positive integer `ticks_per_game_day`.
- `NPCBrain.step()` and `NPCBrain.step_cached_fast()` each advance the TII logical game clock exactly once. `finalize_episode()` does not advance it.
- Retrieval decay and bounded-memory eviction use logical tick + global sequence metadata. Unix `*_at` timestamps remain diagnostic only and are not consulted by recall or eviction.
- TII snapshots require `schema_version=3`; NPCBrain snapshots require `state_version=3`.
- v1/v2 saves are rejected. Unix `updated_at` values cannot be converted reliably into logical `updated_tick` values because they represent different time semantics. Migration requires recreating NPC state; no silent migration is performed.
- UniversalAgentBrain (Agent Brain Preview) remains outside SR-2. Its default `ticks_per_game_day=86400` assumes approximately one interaction per second for TII decay. This is a semantic change from prior wall-clock decay; override the value for the host application's interaction cadence. Approval timeouts remain real-time by design.
## SENTIENCE for GPT — live provider validation scope

- The live integration acceptance suite has been executed successfully only with the **Cerebras API** using model **`gpt-oss-120b`**. The four passing checks cover Arabic fact acknowledgement, recall after server restart, session isolation (`memory_hits == 0` for a fresh session), and retrieval of an Arabic-stored fact from an English question.
- Provider configuration exists for OpenAI, OpenRouter, Gemini's OpenAI-compatible endpoint, and custom OpenAI-compatible endpoints, but those providers and models have **not** been live-validated by this acceptance run. Do not interpret configuration support as verified provider compatibility.
- The current app is a localhost-only prototype. It is not a hosted multi-user service; authentication, CSRF protection, HTTPS, quotas, memory inspection/export/deletion controls, and a production security review remain prerequisites for public deployment.
- The app's retrieval and persistence results do not establish semantic truth verification. LLM-generated responses are not independently verified evidence; claim-level semantic verification remains a separate capability and evaluation track.
