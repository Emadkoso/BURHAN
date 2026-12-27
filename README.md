# BURHAN — Evidence-Centered Cognitive Infrastructure (v2.0.0)

**A model-independent cognitive architecture for applications that need persistent memory, structured beliefs, evidence-aware reasoning, inspectable decisions, and feedback-driven revision.**

BURHAN brings together reusable cognitive components for AI agents, game NPCs, and robotics-oriented applications. It makes key parts of an intelligent system explicit and inspectable: observations, memory, beliefs, evidence, uncertainty, decisions, execution feedback, and revision.

**Core design principle:** the cognitive layer structures information and proposes decisions; the host application retains control of execution.

- **Current release:** v2.0.0
- **Project lineage:** SENTIENCE → BURHAN
- **Repository:** [Emadkoso/BURHAN](https://github.com/Emadkoso/BURHAN)
- **Digital experience:** [BURHAN — Interactive Architecture Overview](https://burhan-digital-experience.netlify.app/)
- **License information:** [Licensing and rights overview](#licensing-and-rights-overview)

---

## The idea

Modern intelligent applications combine models, prompts, memory stores, tools, policies, and application-specific logic. BURHAN provides a reusable software architecture for the cognitive work around those elements.

Its central engineering idea is to connect memory, belief management, evidence evaluation, decision lifecycles, tool coordination, and feedback through explicit interfaces and inspectable state.

The architecture is designed to support multiple model providers and application environments while keeping environment-specific execution under host control.

## Architecture at a glance

| Layer | Core capabilities |
|---|---|
| **NPC Brain** | Structured observations, beliefs, memory, planning, decision lifecycle, uncertainty, and feedback for game entities. |
| **Agent Brain** | Persistent agent memory, retrieval, fact correction, planning, bounded tool orchestration, approvals, and audit records around a host-provided model. |
| **TII 2.0** | Cognitive continuity and memory-oriented architecture for retaining, restoring, and revising information over time. |
| **AL-MIZAN** | Evidence-oriented reasoning principles for distinguishing supported claims, contradiction, uncertainty, and insufficient evidence. |
| **Truth Verifier** | Adapter-based claim evaluation with TRUE / FALSE / UNKNOWN outcomes within its implemented evidence scopes. |
| **Discovery Core** | Research and experimentation components for exploring hypotheses and evaluating candidate outcomes. |
| **QMS-METHQAL and CIM** | Measurement, quality, and computational research components with individual specifications and reproducible tests. |
| **Robotics and engine bridges** | Interfaces connecting cognitive components to external environments while leaving execution authority with the host. |
| **BURHAN MCP** | Local stdio MCP interface exposing selected memory and evidence operations to compatible host applications. |

## The shared cognitive cycle

1. **Observe** — receive structured information from the host environment.
2. **Remember** — retain relevant information and temporal context.
3. **Represent** — maintain beliefs or state with uncertainty and provenance where supported.
4. **Evaluate** — compare claims with available evidence and identify conflicts.
5. **Decide** — produce an inspectable decision or action proposal.
6. **Execute externally** — the host application validates and performs the action.
7. **Review** — receive feedback, record outcomes, and revise information.

## Architectural strengths

### Model-independent cognitive layer
Agent Brain is designed around a model supplied by the host. Memory and orchestration components are separated from model inference, enabling provider adapters and host-controlled model selection.

### Explicit decision and execution boundary
NPC Brain and the integration architecture separate decision proposals from execution authority. The game, simulator, robot stack, or host application remains responsible for carrying out actions.

### Persistent and revisable memory
BURHAN includes persistent memory, retrieval, correction, supersession, temporal context, and history-oriented components. Information can be represented as structured records rather than only accumulated as raw conversation text.

### Evidence-aware reasoning
AL-MIZAN and Truth Verifier provide explicit structures for evidence, contradiction, uncertainty, and UNKNOWN outcomes. This makes the basis of a decision easier to inspect.

### Cross-environment engineering
The repository brings together Python, C++17/native interfaces, C# integration paths, Unity and Godot bridges, robotics-oriented simulations, and MCP connectivity.

### Reproducible engineering workflows
The project includes automated tests, benchmark harnesses, research protocols, CI workflows, and retained evaluation reports. These make implementation behavior and evaluation methods inspectable.

## Demonstrated capabilities and engineering evidence

The repository contains executable implementations, automated tests, integration samples, and workload-specific evaluation artifacts.

- **Unity demonstration:** an owner-run Unity 2021.3.45f1 demonstration reported 15/15 NPC goals, 15/15 keys, and zero failures. A separate Unity Editor demonstration exercised a three-NPC scenario through completion.
- **Godot demonstration:** an owner-run three-NPC sample demonstrated the documented bridge in a running Godot environment.
- **Agent Brain evaluation:** deterministic task suites exercise memory, retrieval, corrections, tool orchestration, and feedback-transfer workflows.
- **Truth Verifier evaluation:** synthetic conformance suites exercise adapter verdict behavior, including TRUE, FALSE, and UNKNOWN outcomes.
- **CIM research:** reproducible hidden-topology and negative-control workflows exercise computational imbalance-propagation hypotheses.
- **Robotics-oriented work:** simulation suites exercise ground-robot and humanoid-oriented software paths.
- **Runtime quality:** CI covers supported Python versions, integration contracts, regression tests, and distribution smoke checks.

For protocols, exact metrics, configurations, and run artifacts, consult the linked research and evaluation records rather than relying on summary claims.

## Repository map

The repository separates the primary `burhan/` package, engine bridges, external integrations, benchmarks, evaluation suites, research, retained results, and documentation. See the [Repository Map](docs/REPOSITORY_MAP.md) for directory ownership and cleanup boundaries.

## Install

Requires Python 3.9+. Install the current source directly from GitHub:

```bash
python -m pip install "git+https://github.com/Emadkoso/BURHAN.git@main"
```

## Standalone core distributions

The repository includes a platform-specific standalone bundle workflow for
Linux x86_64 and Windows x86_64. Each bundle combines the pure-Python wheel
with the matching C++17 native NPC library and an installer that verifies
native loading and the dependency-free quickstart.

See [Standalone Core Bundles](release/standalone/README.md). The workflow
produces downloadable CI artifacts; this does not mean a GitHub Release or
commercially cleared customer package has been published. macOS is not included.

## Developer platform

Install the package and use the developer CLI:

```bash
burhan demo
burhan doctor
burhan doctor --json
```

The diagnostic command reports the local Python runtime, optional native-core
availability, and quickstart status. See the [Developer Platform Guide](docs/DEVELOPER_PLATFORM.md)
for the supported integration surfaces, host responsibilities, and compatibility boundaries.

For a single host-facing API across Agent Brain, NPC Brain, and embodied runtimes,
see the [Cognitive Integration SDK](docs/COGNITIVE_INTEGRATION_SDK.md).

## Run the quickstart

```bash
python -c "from burhan.quickstart import run_demo; print(run_demo())"
```

Expected output:

```text
BURHAN quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
```

The quickstart runs locally, uses the Python standard library, and requires no API key.

## One-command evidence-to-decision walkthrough

Run the complete offline example after installing the package:

```bash
python examples/python/evidence_decision_cycle.py
```

The example follows the canonical host-controlled path:

1. Host signs an evidence-registry record (the embedded issuer key is a demo-only fixture).
2. Warrant evaluates the signed premise.
3. EBI checks the epistemic transition and authority scope.
4. GATE enforces the combined decision before the action callback.
5. UDT verifies the audit hash chain and upstream-reference completeness.

Expected final line: `BURHAN EVIDENCE-TO-DECISION DEMO: PASS`.

The demo is deterministic and makes no network or model API calls. It reports
UDT integrity, gap verification, and engine re-execution separately. A valid
hash chain is not a truth proof; full engine re-execution reports
`REPLAY_UNAVAILABLE` when a recorded engine has no registered replay adapter.
Production hosts must inject issuer keys from a trusted secret manager/KMS;
never use the demo key in a deployment.

## Use NPC Brain

```python
from burhan import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Adapt structured game observations to the NPC runtime.
# The host game executes the returned command.
```

See the [API Reference](docs/API_REFERENCE.md) and [Architecture](docs/ARCHITECTURE.md).

## MCP integration

BURHAN includes a local stdio MCP server that exposes selected PortableMemorySDK memory and evidence operations to MCP-compatible host applications.

- [MCP installation, configuration, and tool reference](integrations/burhan-mcp/README.md)
- The host application supplies model inference and controls tool-call approval.

## Engine integrations

- **Unity:** package, bridge, existing-NPC sample, and portable C# tests.
- **Godot:** GDExtension and GDScript bridge with a documented typed integration path.

See [Unity Developer Onboarding](docs/UNITY_DEVELOPER_ONBOARDING.md), [Godot Existing NPC Tutorial](docs/community/GODOT_EXISTING_NPC_TUTORIAL.md), and the [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md).

## Evidence and research library

- [Head-to-head evaluation protocol](docs/HEAD_TO_HEAD_PROTOCOL.md)
- [CIM research and reproducible experiments](research/cim/)
- [Benchmark protocols and evaluation code](benchmarks/)
- [Retained benchmark report and artifacts](results/REPORT.md)
- [Project status and architecture documentation](docs/)
- [Release history](release/)

Each subsystem has its own implementation, interface, test scope, and evidence record. Consult those records for exact configurations and results.

## Licensing and rights overview

The root project and Python package declare MIT for project-owned material. Individual components, third-party dependencies, and separately noticed files may have their own terms. Review [Rights Audit](docs/RIGHTS_AUDIT.md) and the applicable notices before redistribution or commercial commitments.

---

## Project vision

BURHAN aims to make cognitive infrastructure reusable and inspectable across intelligent applications.

Its defining architectural direction connects **memory, beliefs, evidence, decisions, external execution, and feedback** through software components that can be tested, integrated, and evaluated independently.

The result is a foundation for building systems whose cognitive state and decision processes are explicit parts of the engineering design.
