# SENTIENCE — NPC & Agent Cognitive Runtime (v1.5.1-rc.1)

> **Two specialized cognitive runtimes:** NPC Brain provides offline game-NPC decisions without an LLM in its core path, with deterministic behavior as a design goal validated only within defined test conditions; Agent Brain is a model-agnostic runtime preview that wraps a model supplied by the application. The NPC path has no cloud inference cost; the Agent path inherits the provider, latency, and cost of the configured model.

## Quickstart (English)

For the current validation baseline and support classifications, see [Project Status](docs/PROJECT_STATUS.md).

Install from a repository checkout: `pip install .`

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")
decision = brain.think()
brain.act(decision); print(decision, brain.audit_trail())
```

Interactive demo: [`python -m sentience.demo`](sentience/demo.py).

[Watch the 60-second quickstart](docs/media/quickstart.mp4) · [Raw terminal recording](docs/media/quickstart.cast) · [Video script](docs/VIDEO_SCRIPT.md)<br />
<video controls width="640" src="docs/media/quickstart.mp4">SENTIENCE 60-second quickstart video</video>

[![15-second preview](docs/media/quickstart.gif)](docs/media/quickstart.mp4)

[![SENTIENCE CI](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml) [![Benchmark](https://img.shields.io/badge/benchmark-3360%20episodes-blue)](docs/PERFORMANCE_SCALABILITY_REPORT.md) [![License](https://img.shields.io/badge/license-Proprietary-blue)](LICENSE)

SENTIENCE provides a small offline-first NPC decision API designed for reproducible behavior under defined conditions. Cross-platform bitwise determinism is not claimed universally. The quickstart uses local keyword rules; it does not use a cloud service or an LLM.

## Commercial productization

See the [Commercial Product Plan](docs/COMMERCIAL_PRODUCT_PLAN.md) for the target customer, product packaging, release gates, pilot metrics, and current commercial-readiness status. The [Product Truth and Sales Brief](docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md) is the concise reference for evidence-backed positioning, limitations, and customer questions. SENTIENCE is in commercialization preparation; broader release qualification, reproducible engine-version evidence, and a file-level licensing audit remain open gates.

## Documentation & Quickstart
- **Project Status and Evidence Baseline**: `docs/PROJECT_STATUS.md`
- **Architecture**: `docs/ARCHITECTURE.md`
- **Documentation index**: `docs/README.md`
- **Compatibility Matrix**: `docs/COMPATIBILITY_MATRIX.md`
- **Release readiness checklist**: `release/RELEASE_CHECKLIST.md`
- **API Reference**: `docs/API_REFERENCE.md`
- **Universal Agent Brain (development preview)**: `docs/UNIVERSAL_AGENT_BRAIN.md`
- **Universal NPC Adapter ABI**: `docs/UNIVERSAL_NPC_ADAPTER.md`
- **Production Integration Status**: `docs/PRODUCTION_INTEGRATION.md`
- **Known Limitations & Compatibility**: `docs/KNOWN_LIMITATIONS.md`
- **ABI & Decision Lifecycle**: `docs/ABI_LIFECYCLE_REFERENCE.md`
- **Performance Evidence**: `docs/PERFORMANCE_SCALABILITY_REPORT.md`
- **Unity Existing-NPC Tutorial**: `docs/UNITY_EXISTING_NPC_TUTORIAL.md`
- **Unity Developer Onboarding**: `docs/UNITY_DEVELOPER_ONBOARDING.md`
- **Unity Quickstart & Troubleshooting**: `docs/UNITY_QUICKSTART.md`
- **Honest Limitations**: `docs/LIMITATIONS.md`
- **Unity integration**: fully integrated and operational with SENTIENCE; see [Production Integration Status](docs/PRODUCTION_INTEGRATION.md).
- **Godot integration**: fully integrated and operational with SENTIENCE; see [Godot integration guide](docs/community/GODOT_EXISTING_NPC_TUTORIAL.md).
- **Unreal integration**: community source materials only; runtime operation is not established.

## TII 2.0 Cognitive Engine

`sentience.tii` provides the domain-independent TII 2.0 memory, knowledge graph,
evidence, temporal, prediction, decision, execution, and self-evaluation layers.
It is integrated into `NPCBrain` and is included in JSON save/load snapshots:

```python
from sentience import NPCBrain, TIIEngine

brain = NPCBrain(seed=0, ticks_per_game_day=86400)
tii = TIIEngine(seed=0, ticks_per_game_day=86400)
tii.observe("gate", {"open": True}, source="sensor", evidence_level="verified_fact")
decision = tii.make_decision(
    goal="cross",
    alternatives=[{"name": "wait"}, {"name": "cross"}],
    chosen_option="cross",
)
```

## Universal Agent Brain (Development Preview)

The package also exposes `UniversalAgentBrain`: a provider-neutral middleware runtime
with TII-backed memory, lexical/optional embedding retrieval, allowlisted tools,
human approvals, local persistence, and runtime budgets. It does not include or
train an LLM; the application supplies the model callable and owns provider
credentials. This component remains a development preview and is not production
certified. It wraps a model callable supplied by the host; it is not itself an LLM. See [the Agent Brain guide](docs/UNIVERSAL_AGENT_BRAIN.md).

## When to use SENTIENCE

Use the quickstart `Brain` API for small deterministic prototypes that need
readable reasons and evidence. Use the existing `NPCBrain` and native adapter
when you need the repository's richer grid navigation and cognitive state.
SENTIENCE proposes decisions; your game remains responsible for validating and
executing actions.

For the starter `Brain` API, `audit_trail()` is historical: `decided` means a
decision was generated, not that it is still actionable. Calling `think()` again
supersedes the previous decision for `act()`; only the latest decision for the
current observation can be acted on. Older records remain in history as `decided`.
`act()` records acceptance in the audit trail; it does not move an NPC or execute
a game-side action.

## Comparison

| Approach | Primary model | Difference from SENTIENCE |
|---|---|---|
| Behavior tree (BT) | Hand-authored branching and task execution | SENTIENCE exposes a deterministic decision plus evidence; it does not replace game action execution. |
| GOAP | Goal planning over modeled actions and preconditions | SENTIENCE's quickstart is a compact event-to-decision policy, not a GOAP planner. |
| LLM | Flexible language generation, often variable and/or remote | SENTIENCE NPC Brain is local and deterministic, with less natural-language understanding and no hosted inference cost. |

## العربية

### البدء السريع

من نسخة محلية للمستودع: `pip install .`

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")
decision = brain.think()
brain.act(decision); print(decision, brain.audit_trail())
```

التجربة التفاعلية: [`python -m sentience.demo`](sentience/demo.py). تختلف حالة نشر الحزم باختلاف الإصدار؛ راجع سجل الإصدارات وصفحة PyPI قبل الاعتماد على أي نسخة منشورة.

[شاهد البدء السريع في 60 ثانية](docs/media/quickstart.mp4) · [التسجيل النصي للطرفية](docs/media/quickstart.cast) · [سيناريو الفيديو](docs/VIDEO_SCRIPT.md)<br />
[![معاينة 15 ثانية](docs/media/quickstart.gif)](docs/media/quickstart.mp4)

### المفهوم والاستخدام

يوفر SENTIENCE واجهة قرارات صغيرة وحتمية تعمل محليًا. يستخدم مثال البدء قواعد كلمات مفتاحية بسيطة، دون خدمة سحابية أو نموذج لغوي. استخدم واجهة `Brain` للنماذج الأولية؛ واستخدم `NPCBrain` والمحول الأصلي عند الحاجة إلى التنقل الشبكي والحالة المعرفية الأوسع. تظل اللعبة مسؤولة عن التحقق من الفعل وتنفيذه.

| النهج | الفرق |
|---|---|
| Behavior Tree | تفرع ومهام يكتبها المطور؛ يقدم SENTIENCE قرارًا مع الدليل ولا يستبدل تنفيذ اللعبة. |
| GOAP | تخطيط أهداف وشروط مسبقة؛ واجهة البدء في SENTIENCE سياسة حدث-إلى-قرار وليست مخطط GOAP. |
| LLM | صياغة لغوية مرنة لكن قد تكون متغيرة أو سحابية؛ SENTIENCE محلي وحتمي لكنه أقل فهمًا للغة الطبيعية. |

يتكامل SENTIENCE ويعمل مع Unity وGodot. تكامل Unreal ما زال مصدريًا فقط.

تتضمن الوثائق مرجع الواجهة، ودليل دمج Unity، والقيود المعروفة، ونتائج الأداء. راجع الروابط أعلاه. الإصدار الحالي هو **1.5.1-rc.1**.

## Proprietary licensing

SENTIENCE is being transitioned to a fully proprietary, closed-source commercial product. Access to the private repository does not grant a right to use, copy, modify, or redistribute the source code. Customer use will be limited to compiled deliverables under a separately executed commercial agreement. See [LICENSE](LICENSE), [the draft commercial agreement](LICENSE-COMMERCIAL.md), and [NOTICE](NOTICE).

**Rights qualification:** historical releases and files carrying separate Apache-2.0, AGPL-3.0, or third-party notices remain subject to their applicable terms. The file-level provenance and dependency audit is a release gate; this README does not claim that audit is complete.

## Reproduce All Verified Checks
```bash
make test
make check-version
python3 -m benchmarks.v11_real_game_experiment
python3 -m benchmarks.v11_scalability
sh ./run_full_benchmark.sh
```


### Logical game-time memory (Schema v3)

`NPCBrain` and `TIIEngine` require an explicit positive integer `ticks_per_game_day`. `NPCBrain.step()` and `step_cached_fast()` advance the logical clock exactly once. Memory retrieval and bounded-memory eviction use persisted logical tick/sequence metadata, never Unix wall-clock timestamps. TII snapshots use schema v3; v1/v2 snapshots are rejected because wall-clock timestamps cannot be converted reliably into logical game ticks. Recreate NPC state when upgrading.
