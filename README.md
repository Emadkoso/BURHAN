<!--
SENTIENCE public repository landing page.
Keep product claims aligned with docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md
and docs/PROJECT_STATUS.md.
-->

<div align="center">

# SENTIENCE (v1.5.1-rc.1)
### A Mind for Every Machine.

**Universal Cognitive Infrastructure for Agents, NPCs, and Embodied Systems**

A modular cognitive runtime that connects observation, memory, evidence-aware state, planning, and inspectable decisions — while the host application remains in control of execution.

[Architecture](docs/ARCHITECTURE.md) · [Quick Start](#quick-start) · [Documentation](#documentation) · [Project Status](docs/PROJECT_STATUS.md)

</div>

---

## Give your systems more than a response. Give them a cognitive runtime.

Modern AI applications often need more than a model call. They need state that survives between tasks, decisions that can be inspected, bounded tool execution, evidence handling, and a clear boundary between what a system proposes and what the application actually does.

**SENTIENCE is built as that runtime layer.**

It brings several connected engineering efforts under one product architecture:

- **NPC Brain** — a local decision runtime for game characters.
- **Universal Agent Brain** — model-wrapping middleware with memory and controlled tool orchestration.
- **TII** — structured cognitive state and memory components.
- **AL-MIZAN** — evidence assessment and explicit accept / abstain / conflict outcomes in the Python NPC path.
- **Embodied Adapter** — a native interface for connecting supported structured observations and decisions to an external executor.
- **Simulation & Evaluation** — test environments and reproducible harnesses for examining behavior and system contracts.

These are related components, not one monolithic model. Each has its own scope, integration contract, and validation status.

## One platform. Distinct cognitive runtimes.

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>NPC Brain</h3>
      <strong>Local cognition for game characters.</strong>
      <p>Processes structured world observations and returns proposed decisions with inspectable state and evidence metadata. The core decision path does not require a hosted LLM.</p>
      <ul>
        <li>Local decision runtime</li>
        <li>Belief and world-state handling</li>
        <li>Planning and decision telemetry</li>
        <li>Host-owned action execution</li>
      </ul>
      <sub>Primary product focus</sub>
    </td>
    <td width="50%" valign="top">
      <h3>Universal Agent Brain</h3>
      <strong>Runtime middleware around a model you provide.</strong>
      <p>Wraps a host-supplied model callable with structured memory, retrieval, bounded allowlisted tool orchestration, approval requests, persistence snapshots, and audit records.</p>
      <ul>
        <li>Provider-neutral model adapter</li>
        <li>TII-backed memory and retrieval</li>
        <li>Tool budgets and approval boundaries</li>
        <li>Persistence and audit records</li>
      </ul>
      <sub>Development preview — not a foundation model</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>TII Cognitive Components</h3>
      <strong>Structured state across interactions.</strong>
      <p>Memory, temporal state, retrieval, and persistence mechanisms used by the relevant runtime paths. Persistence behavior differs by implementation; see the architecture documentation.</p>
    </td>
    <td width="50%" valign="top">
      <h3>AL-MIZAN Evidence Assessment</h3>
      <strong>Make uncertainty explicit.</strong>
      <p>Assesses evidence metadata supplied by the host and can return ACCEPT, ABSTAIN, or CONFLICT. It does not independently prove that a source or claim is objectively true.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Universal Embodied Adapter</h3>
      <strong>A defined boundary between decisions and action.</strong>
      <p>Native C ABI for supported structured observations, decision lifecycle, cancellation requests, feedback, and state save/load. The external game or simulator remains responsible for execution.</p>
    </td>
    <td width="50%" valign="top">
      <h3>Simulation & Evaluation</h3>
      <strong>Test behavior before making claims.</strong>
      <p>Offline simulation scenarios, deterministic replay checks, stress tests, and evaluation harnesses help validate specific contracts. Passing a fixture is not proof of general intelligence.</p>
    </td>
  </tr>
</table>

## How SENTIENCE fits into an application

```text
        GAME / AGENT / SIMULATION / ROBOTICS HOST
                         |
              Structured observations
                         |
                         v
                 SENTIENCE RUNTIMES
          +--------------+--------------+
          |                             |
       NPC Brain                  Agent Brain Preview
     Local decisions             Host-supplied model
          |                       + TII memory/tools
          |                             |
          +--------------+--------------+
                         |
              Proposed decision /
              bounded tool request
                         |
                         v
              HOST POLICY & EXECUTOR
          Validate · Approve · Execute
                         |
                         v
               Actual outcome feedback
                         |
                         +------> Next observation
```

**The host stays in charge.** SENTIENCE does not take ownership of game physics, movement, animation, permissions, user identity, provider credentials, or external side effects. A proposed or accepted action is not proof that it was completed.

## Where it can be used

- **Game development:** add an inspectable decision layer to NPC behavior while retaining the game's existing controller and executor.
- **AI agents:** add structured memory, retrieval, bounded tool workflows, approvals, and auditability around a model already selected by the application.
- **Simulation and embodied systems:** connect supported observations and decision contracts to an external simulator or executor, then evaluate the behavior under controlled scenarios.

These are target application areas, not blanket compatibility or production-readiness guarantees. Check the compatibility matrix and known limitations before selecting a deployment target.

## Quick start

Requirements: Python 3.9 or newer.

Clone the repository and install the package in editable mode:

```bash
git clone https://github.com/Emadkoso/Npc-brain-.git
cd Npc-brain-
python -m pip install -e .
python -m sentience.evaluator_demo
```

Build the local evaluation bundle, including the native C++17 library:

```bash
make release-eval
```

See the [Evaluator Guide](docs/EVALUATOR_GUIDE.md) for the evaluation workflow. The current evaluation bundle includes Python source; it is not a binary-only commercial SDK.

## Example: a local NPC decision

```python
from sentience import NPCBrain, TIIEngine

brain = NPCBrain(seed=0, ticks_per_game_day=86400)
tii = TIIEngine(seed=0, ticks_per_game_day=86400)

tii.observe(
    "north_gate",
    {"state": "closed"},
    source="direct_sensor",
    evidence_level="verified_fact",
)

decision = tii.make_decision(
    goal="cross safely",
    alternatives=[{"name": "wait"}, {"name": "cross"}],
    chosen_option="wait",
    reasons=["Re-check the gate before crossing."],
)

print(decision.chosen_option)
```

This example demonstrates a structured decision record. It does not execute movement. The host application must validate the decision, execute it through its own systems, and report the actual outcome.

## Engineering principles

1. **Inspectable over opaque** — expose structured state, decisions, and diagnostic records.
2. **Evidence-aware, not all-knowing** — represent source claims and uncertainty without pretending to prove objective truth.
3. **Bounded by design** — keep runtime budgets, tool allowlists, and explicit lifecycle contracts.
4. **Host-controlled execution** — the application owns permissions, validation, and side effects.
5. **Measured, not marketed by assumption** — compare against alternatives using the same workload, seeds, hardware, and acceptance criteria.

## Experimental evidence: source-trust decision path

The current research branch contains a controlled 60-seed integration diagnostic in which calibrated source trust is consumed by the real `NPCBrain.step()` decision path, including subgoal selection and movement.

- Calibrated-source fixture: **60/60 reached** the goal; mean completion was 26 steps.
- Same signs from previously unseen sources: **0/60 reached**.
- No-sign control: **0/60 reached**.
- The two control groups exhausted the 40-step episode budget: **0 deaths, 60 timeouts** in each group. They did not die from hazards or energy depletion; this fixture has neither.
- In a separate NPCBrain decision-path drift probe, a source first earned six verified supports (trust `0.754853`), then its next claim was contradicted. Trust fell to `0.251941` after that first contradiction, and the next decision no longer selected its claim (`trusted_claim_goal` → `frontier`).
- A component-only 6-true/4-false drift probe also crossed below the `0.45` selection threshold on the first false observation. A 20%-noise source finished at `0.474421`, narrowly above the threshold; a new source starts at `0.35`.
- Source IDs are randomized opaque identifiers.

This is evidence that calibrated trust can affect NPCBrain decisions and task completion in this specific open-grid fixture. It is **not** evidence of superiority on `hardest_test.py`, adversarial navigation, survival, or general real-world performance. The research changes are in [PR #100](https://github.com/Emadkoso/Npc-brain-/pull/100), which remains unmerged pending broader evaluation.

## Current status

<sub>Package version: <code>1.5.1-rc.1</code> · Development status: Beta</sub>

SENTIENCE contains working components and automated tests, but the product is **not presented as a fully production-qualified commercial SDK**.

| Component | Current position |
|---|---|
| NPC Brain | Primary product focus; local decision runtime |
| Universal Agent Brain | Development preview; live-model reasoning uplift is not established |
| TII | Multiple memory/state implementations; persistence scope varies by runtime |
| AL-MIZAN | Evidence assessment in the Python NPC path; not an objective-truth oracle |
| Unity | Runtime integration exists; check target-version and release acceptance requirements |
| Godot | Integration exists with a documented 2D bridge scope; check the compatibility matrix |
| Unreal | Source material only; runtime integration is not established |
| Embodied Adapter | Native ABI with a defined structured-observation scope; not a universal perception/action interface |
| Robot hardware | No hardware safety certification or real-robot deployment claim |
| Performance | Historical workload-specific measurements; engine-bridge performance is not established |
| Commercial release | Rights, packaging, engine acceptance, and operational release gates remain |

For exact evidence, open the [Project Status and Evidence Baseline](docs/PROJECT_STATUS.md), [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md), [Known Limitations](docs/KNOWN_LIMITATIONS.md), and [Performance Report](docs/PERFORMANCE_SCALABILITY_REPORT.md).

## Documentation

| Start here | What you'll find |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | System boundaries and component relationships |
| [Universal Agent Brain](docs/UNIVERSAL_AGENT_BRAIN.md) | Agent middleware, memory, tools, and host responsibilities |
| [Universal NPC Adapter ABI](docs/UNIVERSAL_NPC_ADAPTER.md) | Native ABI, decision lifecycle, feedback, and persistence |
| [API Reference](docs/API_REFERENCE.md) | Public API reference |
| [Evaluator Guide](docs/EVALUATOR_GUIDE.md) | Run the local evaluation |
| [Project Status](docs/PROJECT_STATUS.md) | Validation baseline and evidence classifications |
| [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md) | Engine and platform scope |
| [Known Limitations](docs/KNOWN_LIMITATIONS.md) | Current limitations and unverified work |
| [Performance Report](docs/PERFORMANCE_SCALABILITY_REPORT.md) | Historical measurements and methodology |
| [Product Truth & Sales Brief](docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md) | Approved positioning and claim boundaries |
| [Commercial Product Plan](docs/COMMERCIAL_PRODUCT_PLAN.md) | Productization plan and release gates |
| [Changelog](CHANGELOG.md) | Change history |

## Licensing and commercial status

The repository's licensing and rights position is qualified and must be reviewed at the file and release-artifact level. Historical files, third-party components, and previously distributed copies may have separate applicable terms. The rights/provenance audit and commercial release qualification are not complete.

Do not assume that the current repository snapshot is a cleared binary-only commercial distribution. See [IP Audit](IP_AUDIT_CLEANUP.md) and [Rights Audit](docs/RIGHTS_AUDIT.md).

---

<div align="center">

**SENTIENCE**

*Intelligence is the model. Cognition is the system.*

Built for developers who want decisions they can inspect, evaluate, and control.

</div>
