# BURHAN — Product Positioning and Adoption Brief

**Product identity:** BURHAN — cognitive infrastructure for intelligent applications.

## 1. Product definition

**BURHAN is a local-first cognitive runtime for game NPCs and structured agents, combining decision, memory, evidence-aware state, and inspectable records.**

It provides software components that help developers represent what an intelligent system observes, remembers, believes, evaluates, decides, and learns from feedback. The host application retains authority over its policies and external action execution.

## 2. Two complementary runtime paths

### NPC Brain

A local decision runtime for game NPCs. It processes structured observations and returns proposed decisions with inspectable state and evidence metadata.

**Developer value**
- A local decision layer that does not require a hosted LLM in the per-frame decision loop.
- Structured observation input and decision output.
- Decision identifiers and feedback lifecycle at the adapter boundary.
- A bridge architecture designed to connect with existing NPC controllers.
- Explicit separation between decision proposals and game-side action execution.

### Universal Agent Brain

Provider-neutral middleware around a model supplied by the host application.

**Developer value**
- TII-backed persistent memory and contextual retrieval.
- Bounded tool orchestration and configurable controls.
- Approval requests and tool allowlists.
- Persistence snapshots and auditable agent/tool records.
- Provider integration through a host-configured model callable and HTTP adapter.

Agent Brain organizes the runtime around a model; it is not itself a foundation model.

## 3. The BURHAN capability map

| Area | Capabilities |
|---|---|
| NPC runtime | Local decision path, structured observations, decision lifecycle, feedback, and inspectable state |
| Native core | C++17 core, C ABI, native consumer tests, and lifecycle checks |
| Python SDK | Python package and automated CI coverage across the recorded supported-version matrix |
| Unity | Unity package, runtime bridge, existing-NPC sample, portable C# tests, and owner-demonstrated Unity 2021.3.45f1 scenario |
| Godot | GDExtension, GDScript bridge, and owner-demonstrated Godot 4 three-NPC scenario |
| Agent Brain | Persistent memory, retrieval, bounded orchestration, approvals, persistence, audit records, and evaluation tooling |
| AL-MIZAN | Evidence and provenance assessment with explicit support, contradiction, and uncertainty outcomes in implemented paths |
| Research systems | QMS-METHQAL, CIM, Discovery Core, and reproducible research/benchmark workflows |
| Robotics | Simulation-oriented software paths and integration interfaces |
| MCP | Local stdio MCP server exposing selected memory and evidence operations |

## 4. Demonstrated integrations

### Unity

The owner-provided Unity 2021.3.45f1 demonstration reports 15/15 NPC goals reached, 15/15 keys collected, zero failures, and 0.28 ms total frame tick for 15 brains in that recorded run. The repository also contains a Unity package, runtime bridge, sample adapter, portable C# tests, and snapshot DTO contract.

### Godot

The owner-provided Godot 4 demonstration shows a running scene with three NPC status panels. The repository includes a GDExtension and GDScript bridge, with a documented typed attachment path using Node2D / CharacterBody2D.

## 5. Engineering and research evidence

BURHAN includes automated CI and regression workflows, Python distribution and installation checks, native C++ and C ABI lifecycle tests, Agent Brain runtime and evaluation suites, Truth Verifier synthetic conformance tests, CIM hidden-topology and negative-control research workflows, ground-robot and humanoid-oriented simulation suites, and retained benchmark protocols, reports, and artifacts.

For exact configurations, metrics, source revisions, and evaluation artifacts, see [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), [Performance Report](PERFORMANCE_SCALABILITY_REPORT.md), and the [benchmark library](../benchmarks/).

## 6. Product architecture

1. **Memory as structured state** — retain information with temporal context and correction workflows.
2. **Evidence as an explicit input** — represent support, contradiction, provenance, and uncertainty.
3. **Decisions as inspectable outputs** — expose proposals and decision records to the host.
4. **Execution under host authority** — keep game, application, or robotics environment control in the integrating system.
5. **Feedback as a lifecycle** — record outcomes and use them in supported memory and evaluation workflows.
6. **Reusable integration boundaries** — connect components through defined Python, native, C#, engine, and MCP interfaces.

## 7. Adoption model

The project owner's adopted direction is **open source + paid engineering services**. Potential service categories include Unity/game integration, custom adapters, engineering and customization, maintenance, developer training, and technical consulting. Each engagement is defined by its specific project, engine, platform, deliverables, and acceptance criteria.

Licensing terms remain component-specific. Review [Rights Audit](RIGHTS_AUDIT.md) and the applicable repository notices for redistribution and commercial-use decisions.

## 8. Recommended public description

> BURHAN is a local-first cognitive runtime for game NPCs and structured agents. It brings together persistent memory, evidence-aware state, inspectable decision proposals, bounded tool orchestration, and feedback workflows. With Python, C++17, C#, Unity, Godot, robotics-oriented simulation, and MCP integration paths, BURHAN gives developers a reusable foundation for building intelligent applications while keeping execution authority in the host system.
