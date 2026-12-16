# SENTIENCE — NPC Cognitive Runtime (v1.5.1-rc.1)

**SENTIENCE is a local cognitive decision runtime for game NPCs, with a separate model-wrapping Agent Brain preview.** It turns structured observations into proposed decisions and inspectable evidence/state records. The game retains authority over movement, physics, animation, permissions, and final action execution.

> **Product boundary:** NPC Brain's core decision path does not require a hosted LLM. Universal Agent Brain is a development preview that wraps a model callable supplied by the host; it is not a foundation model and inherits the provider's latency and cost.

## Why evaluate it

- **Local NPC decision path:** no hosted inference call is required for the core NPC runtime.
- **Evidence-aware behavior:** tracks source claims and can lower trust when a claim conflicts with direct observation.
- **Temporal state:** TII Schema v3 records logical ticks, update sequences, and superseded state history.
- **Inspectable decisions:** decision metadata and audit records help teams debug and evaluate behavior.
- **Host-controlled execution:** SENTIENCE proposes; the game validates and executes.

SENTIENCE is not positioned as a universal replacement for Behavior Trees, GOAP, or LLMs. A Behavior Tree can be simpler for stable hand-authored behavior; GOAP may be preferable when explicit action planning is central; an LLM may be preferable for open-ended language interaction. The right choice is the one that wins a controlled evaluation on the studio's workload.

## Five-minute evaluation

Requirements: Python 3.9+; Linux x86_64 and a C++17 compiler only when building the native evaluation bundle.

```sh
python -m pip install -e .
python -m sentience.evaluator_demo
```

Build a local bundle including the compiled C++17 library:

```sh
make release-eval
```

See [Evaluator Guide](docs/EVALUATOR_GUIDE.md). The current evaluation bundle includes Python source and is **not** a binary-only commercial SDK.

## Evidence snapshot

The following are historical measurements recorded in the repository's [Performance and Scalability Report](docs/PERFORMANCE_SCALABILITY_REPORT.md), not a new run performed by this documentation change:

| Harness | Workload | Recorded result | Correct interpretation |
|---|---:|---:|---|
| Native C++ batch | 2,000 NPCs | 1,926.56 C++ FPS; 0.519 ms/frame | Native batch loop only; not engine frame rate |
| Python + native end-to-end | 2,000 NPCs | 57.05 group FPS | End-to-end harness result under the report's specific setup |
| Python NPCBrain | 1,000 NPCs | 1.36 group ticks/s; p95 0.5475 ms per brain step | Python simulation; not a rendered game frame rate |

Environment in the report: Linux x86_64, Python 3.12.3, AMD EPYC 9V74 host, one CPU available to the process. Workload and methodology limitations are documented in the report. **No 10,000-NPC result, zero-CPU claim, or universal capacity guarantee is established.** Engine bridge performance remains unmeasured in that report.

## Comparison by engineering trade-off

| Approach | Strength | Trade-off relative to SENTIENCE |
|---|---|---|
| Behavior Trees (BT) | Transparent, authored control flow; mature tooling | Behavior is primarily authored by the game team; SENTIENCE offers a reusable evidence/state decision runtime, not a universal BT replacement |
| GOAP | Explicit goal-directed planning over modeled actions | Requires a suitable action/precondition model; SENTIENCE's quickstart policy is not a GOAP planner |
| Cloud LLM | Flexible language and broad semantic generation | Network, provider cost, latency, and output-control requirements; not required for NPC Brain's core path |
| Local LLM | Local inference and model flexibility | Model deployment, memory/compute footprint, and inference latency remain host concerns; not required for NPC Brain's core path |
| SENTIENCE NPC Brain | Structured local decisions, evidence tracking, temporal state, host-owned execution | Requires structured observations and integration; not a general language model and not a substitute for the game's executor |

This is a capability comparison, not a measured head-to-head superiority claim. Use the same scenarios, seeds, hardware, and acceptance criteria when comparing implementations.

## Architecture

- **Python SDK:** `Brain`, `NPCBrain`, `BeliefStore`, TII 2.0, audit and scheduler APIs.
- **Native core:** C++17 implementation exposed through a C ABI and Python bridge.
- **Unity:** runtime integration exists; verify the exact package, engine version, platform, and Editor/Play Mode acceptance before production use.
- **Godot:** runtime integration exists with documented 2D bridge scope; do not infer 3D support.
- **Unreal:** community source material only; runtime operation is not established.
- **Universal Agent Brain:** separate model-wrapping preview, not production-certified.

Start with [Architecture](docs/ARCHITECTURE.md), [API Reference](docs/API_REFERENCE.md), and [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md).

## Commercial and IP status

The intended model for new, rights-cleared SENTIENCE components is proprietary and closed-source. The repository's root license is qualified: it applies only to material for which the licensor holds the necessary rights and does not override third-party, contributor, file-level, or historical terms.

The full file-level rights, contributor provenance, bundled native binary provenance, dependency SBOM, historical distribution review, and legal review are **not complete**. No customer-facing commercial license agreement is included in this repository. See [IP Audit](IP_AUDIT_CLEANUP.md) and [Rights Audit](docs/RIGHTS_AUDIT.md). Do not treat this repository or current evaluation bundle as a cleared binary-only commercial release.

## Project status and documents

- [Project Status and Evidence Baseline](docs/PROJECT_STATUS.md)
- [Product Truth and Sales Brief](docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md)
- [Commercial Product Plan](docs/COMMERCIAL_PRODUCT_PLAN.md)
- [Performance and Scalability Report](docs/PERFORMANCE_SCALABILITY_REPORT.md)
- [Evaluator Guide](docs/EVALUATOR_GUIDE.md)
- [IP Audit and Cleanup](IP_AUDIT_CLEANUP.md)
- [Changelog](CHANGELOG.md)

## Quick API example

```python
from sentience import NPCBrain, TIIEngine

brain = NPCBrain(seed=0, ticks_per_game_day=86400)
tii = TIIEngine(seed=0, ticks_per_game_day=86400)
tii.observe("north_gate", {"state": "closed"}, source="direct_sensor", evidence_level="verified_fact")
decision = tii.make_decision(
    goal="cross safely",
    alternatives=[{"name": "wait"}, {"name": "cross"}],
    chosen_option="wait",
    reasons=["Re-check the gate before crossing."],
)
print(decision.chosen_option)
```

`NPCBrain.step()` and `TIIEngine` manage cognitive state; they do not execute game movement. The host must validate decisions and report actual outcomes.
