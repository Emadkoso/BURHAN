<!-- SENTIENCE README: developer-first landing page -->

<div align="center">

# SENTIENCE

### Give every NPC a mind.

**A local cognitive decision runtime for game characters — built for decisions your team can inspect, test, and control.**

[60-second demo](docs/media/quickstart.mp4) · [Quickstart](#get-started-in-2-minutes) · [Architecture](docs/ARCHITECTURE.md) · [Unity integration](docs/UNITY_QUICKSTART.md) · [Commercial pilot](docs/COMMERCIAL_PRODUCT_PLAN.md)

[![CI](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.5.1--rc.1-informational)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-Proprietary-blue)](LICENSE)

</div>

---

## Your NPC logic deserves more than a black box.

Traditional game AI often means hand-maintained branches, scattered state, and difficult-to-inspect decisions. SENTIENCE adds a **separate decision layer** that turns structured observations into proposed actions with inspectable decision information.

Your game remains in charge of what happens next.

<div align="center">

[![Watch the SENTIENCE quickstart](docs/media/quickstart.gif)](docs/media/quickstart.mp4)

<sub>15-second preview · <a href="docs/media/quickstart.mp4">Watch the full 60-second demo</a></sub>

</div>

## What SENTIENCE does

- **Decides locally:** NPC Brain's core decision path does not require a hosted LLM.
- **Makes decisions inspectable:** review the decision and its available evidence/audit information.
- **Keeps control with your game:** your application validates and executes actions, then reports the actual outcome.
- **Supports measurable evaluation:** compare it against your current controller on the same scenario and acceptance criteria.

> **The boundary is deliberate:** SENTIENCE proposes a decision. Your game owns movement, physics, animation, combat, permissions, and final execution.

## Get started in 2 minutes

The repository currently provides a local checkout install. A public PyPI installation should not be assumed for this release candidate.

```bash
git clone https://github.com/Emadkoso/Npc-brain-.git
cd Npc-brain-
pip install .
```

Then run the starter API:

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")

decision = brain.think()
brain.act(decision)

print(decision)
print(brain.audit_trail())
```

Or launch the interactive demo:

```bash
python -m sentience.demo
```

**Important:** this starter example uses local keyword rules. It is a compact API demonstration, not a claim of human-like language understanding.

## How it fits into your game

```text
Game world
   │
   ▼
Structured observations
   │
   ▼
SENTIENCE NPC Brain
   │
   ▼
Proposed decision + inspectable information
   │
   ▼
Your game's validation and action executor
   │
   ▼
Actual outcome feedback
   └──────────────► next observation
```

SENTIENCE does not take ownership of your game's runtime. Your controller remains the authority for whether an action is valid and what actually happens.

## Choose the right component

### NPC Brain — primary focus

A local decision runtime for game NPCs. Use the starter `Brain` API for small prototypes, or the existing `NPCBrain` and native adapter when you need the repository's richer navigation and cognitive state.

### Universal Agent Brain — development preview

A separate middleware runtime that wraps a model callable supplied by your application. It adds memory, retrieval, allowlisted tool orchestration, approval requests, persistence, and audit records.

It does **not** include, train, or replace an LLM. It is not production-certified; see the [Agent Brain guide](docs/UNIVERSAL_AGENT_BRAIN.md).

## Where it fits — and where it doesn't

| Approach | What it is good at | SENTIENCE's relationship |
|---|---|---|
| Behavior Trees | Clear, hand-authored branching and task execution | Can be evaluated beside an existing controller; not a universal replacement. |
| GOAP | Goal planning over modeled actions and preconditions | The starter API is an event-to-decision policy, not a GOAP planner. |
| LLM-driven behavior | Flexible natural-language interaction | NPC Brain is local and more constrained; it does not offer equivalent language understanding. |

**The honest test:** if a Behavior Tree already solves your problem simply and reliably, keep it. SENTIENCE earns a place only when a controlled evaluation shows a meaningful benefit.

## Engine integration status

- **Unity:** runtime integration exists. Check the [Unity quickstart](docs/UNITY_QUICKSTART.md) and [production integration status](docs/PRODUCTION_INTEGRATION.md) for scope and remaining acceptance gates.
- **Godot:** runtime integration exists; the documented bridge is 2D-oriented. See the [Godot guide](docs/community/GODOT_EXISTING_NPC_TUTORIAL.md).
- **Unreal:** source/community materials only; runtime integration is not established.

Integration existing in the repository does not mean every engine version, sample scene, or release target has passed editor and gameplay acceptance.

## Evaluate it against your current system

We recommend starting with **one NPC, one gameplay scenario, and one measurable problem**.

A fair pilot compares SENTIENCE with your current controller using the same scenario, seeds, executor, hardware, and acceptance criteria. Useful measures include task success, decision latency, invalid actions, recovery behavior, integration effort, and debugging time.

- [Demo evaluation protocol](docs/DEMO_EVALUATION_PROTOCOL.md) — a repeatable test plan, not a completed comparative result.
- [Commercial product plan](docs/COMMERCIAL_PRODUCT_PLAN.md) — target customer, pilot scope, release gates, and current readiness.
- [Product truth and sales brief](docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md) — evidence-backed claims and customer FAQs.

**Interested in a Unity design-partner pilot?** Start with a bounded evaluation of one existing NPC archetype. No claim of universal superiority or production readiness is implied.

## Evidence, limitations, and documentation

We separate implemented features, CI-tested checks, runtime integration, proposed work, and unmeasured claims. A successful CI job proves only the checks that actually ran.

- [Project status and evidence baseline](docs/PROJECT_STATUS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API_REFERENCE.md)
- [Compatibility matrix](docs/COMPATIBILITY_MATRIX.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Performance and scalability report](docs/PERFORMANCE_SCALABILITY_REPORT.md)
- [Production integration status](docs/PRODUCTION_INTEGRATION.md)
- [Release readiness checklist](release/RELEASE_CHECKLIST.md)
- [Full documentation index](docs/README.md)

### Reproduce repository checks

```bash
make test
make check-version
python3 -m benchmarks.v11_real_game_experiment
python3 -m benchmarks.v11_scalability
sh ./run_full_benchmark.sh
```

Benchmark outputs depend on the exact code, workload, hardware, seeds, and test conditions. They are not rendered game FPS guarantees or universal NPC-capacity promises.

## العربية

### امنح كل شخصية غير لاعبة عقلًا قابلًا للفحص والتحكم.

SENTIENCE طبقة قرارات محلية لشخصيات الألعاب. تستقبل ملاحظات منظّمة عن العالم، وتقترح قرارات يمكن فحصها؛ بينما تبقى الحركة والفيزياء والرسوم القتالية والتنفيذ الفعلي تحت سيطرة لعبتك.

**ابدأ بالتجربة:** استنسخ المستودع، ثبّت الحزمة محليًا، ثم شغّل `python -m sentience.demo`.

- [شاهد العرض السريع](docs/media/quickstart.mp4)
- [دليل البدء](docs/UNITY_QUICKSTART.md)
- [حالة المشروع والأدلة](docs/PROJECT_STATUS.md)
- [القيود المعروفة](docs/KNOWN_LIMITATIONS.md)
- [خطة التقييم التجاري](docs/COMMERCIAL_PRODUCT_PLAN.md)

تكامل Unity وGodot موجود، مع ضرورة مراجعة نطاق الدعم والاختبارات لكل إصدار. تكامل Unreal التشغيلي غير مثبت. أما Universal Agent Brain فهو معاينة تطويرية تلتف حول نموذج يوفّره التطبيق، وليس نموذجًا لغويًا مستقلًا.

## Licensing

SENTIENCE is transitioning toward proprietary commercial distribution for rights-cleared components. The repository is currently public; public visibility does not itself grant a permissive reuse license. Historical files and releases with separate license terms remain subject to those terms. The file-level rights and dependency audit is not complete.

See [LICENSE](LICENSE), [draft commercial agreement](LICENSE-COMMERCIAL.md), and [NOTICE](NOTICE). This README does not claim that commercial release qualification is complete.
