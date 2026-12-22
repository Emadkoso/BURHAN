# BURHAN — The Evidence Kernel (v2.0.0)

**A model-independent cognitive architecture for systems that must remember, reason about evidence, make decisions, act, and review outcomes.**

BURHAN (formerly SENTIENCE) is an engineering project exploring a reusable cognitive layer across AI agents, game NPCs, robotics-oriented systems, and other decision-making applications. Its central idea is to make important parts of a system's cognitive process explicit and inspectable: observations, memory, beliefs, evidence, uncertainty, decisions, execution feedback, and revision.

BURHAN is not a foundation model, a game engine, or a claim that software can guarantee truth. It is an attempt to provide infrastructure around intelligent systems so that their state, decisions, evidence, and feedback can be represented and examined rather than being left entirely inside a model or application.

**The host application remains responsible for validating and executing actions.** BURHAN can structure and propose decisions; it does not silently take control of the environment.

- **Current release:** v2.0.0
- **Project lineage:** SENTIENCE → BURHAN
- **Primary repository:** [Emadkoso/BURHAN](https://github.com/Emadkoso/BURHAN)
- **Live digital experience:** [BURHAN — Digital Experience](https://burhan-digital-experience.netlify.app/) — interactive overview of the cognitive cycle, architecture, and scoped project evidence.
- **License:** see [Licensing and rights status](#licensing-and-rights-status)

---

## Why BURHAN exists

Intelligent applications commonly assemble models, prompts, memory stores, tools, policies, and application-specific logic. These pieces can work, but their relationships are often scattered across the host application or coupled to a particular model provider.

BURHAN explores a different engineering approach: provide reusable structures for the cognitive work surrounding a model or autonomous entity.

The architectural question is:

> Can memory, belief management, evidence evaluation, decision lifecycles, tool coordination, and feedback be represented as reusable infrastructure across different kinds of intelligent systems?

That is the problem BURHAN is designed to investigate.

Its potential value is not limited to making one NPC navigate better or making one language model answer one question more accurately. The larger ambition is to reduce the need to rebuild these cognitive mechanisms separately in every application, while making their operation easier to inspect, test, and improve.

This is an architectural direction under active validation—not a claim that every component is complete, universally integrated, or superior to every alternative.

## The architecture

BURHAN brings together related capabilities that can be used in different application contexts. They are not all at the same maturity level, and not every integration uses every component.

| Layer / subsystem | Responsibility |
|---|---|
| **NPC Brain** | Structured observations, beliefs, memory, planning, decision lifecycle, uncertainty, and feedback for game entities. |
| **Agent Brain** | Persistent agent memory, retrieval, fact correction, planning, bounded tool orchestration, approvals, and audit records around a host-provided model. |
| **TII 2.0** | Cognitive continuity and memory-oriented architecture: retaining, restoring, and revising information over time. |
| **AL-MIZAN** | Evidence-oriented reasoning principles: distinguishing supported claims, uncertainty, contradiction, and insufficient evidence. |
| **Truth Verifier** | Adapter-based evaluation of claims against evidence explicitly supplied to it, with TRUE / FALSE / UNKNOWN outcomes within implemented scopes. |
| **Discovery Core** | Research and experimentation-oriented components for exploring hypotheses and evaluating candidate outcomes. |
| **QMS-METHQAL and CIM** | Experimental quality, measurement, and computational components; their research scope should be assessed from their individual specifications and tests. |
| **Robotics and engine bridges** | Interfaces that connect cognitive components to external environments while leaving environment-specific execution with the host. |

### The shared cognitive cycle

The architectural direction can be summarized as a cycle:

1. **Observe** — receive structured information from the host environment.
2. **Remember** — retain relevant information and its temporal context.
3. **Represent** — maintain beliefs or state with uncertainty and provenance where supported.
4. **Evaluate** — compare claims with available evidence and identify missing or conflicting information.
5. **Decide** — produce an inspectable decision or action proposal.
6. **Execute externally** — the host application validates and performs the action.
7. **Review** — receive feedback, record outcomes, and revise information where the relevant implementation supports it.

This cycle is the unifying architectural idea. It does not mean every subsystem currently implements every stage, or that the entire cycle is already identical across Python, C#, C++, Unity, Godot, and robotics-oriented paths.

## What makes the approach distinctive

### 1. Cognitive infrastructure separated from the model

Agent Brain is designed as a layer around a model supplied by the host, rather than as a replacement foundation model. This creates the possibility of retaining memory and orchestration logic while changing the underlying model or provider.

The degree of portability still depends on adapters, contracts, and integration-specific behavior.

### 2. Decision-making separated from execution

NPC Brain and the integration architecture distinguish a proposed decision from the host application's authority to execute it. This boundary matters in games, simulations, and other systems where the environment must retain control over movement, actions, and safety constraints.

### 3. Memory treated as revisable information

The project includes persistent memory and fact-lifecycle work, including correction and supersession concepts. The goal is not merely to accumulate conversation history, but to represent information that can be retrieved and revised.

### 4. Evidence and uncertainty made explicit

AL-MIZAN and Truth Verifier explore ways to distinguish evidence-supported outcomes from contradiction or insufficient information. The verifier only evaluates evidence supplied through its implemented adapters; it does not independently authenticate sources or establish universal objective truth.

### 5. One architectural direction across different environments

The project explores reuse across agents, NPCs, and robotics-oriented systems. That is a design objective supported by implemented components and selected integrations—not a blanket claim of drop-in compatibility with every engine, robot, model, or application.

---

## Evidence: what has actually been exercised

BURHAN is not only a conceptual proposal. The repository contains executable code, tests, integration material, and workload-specific evaluation results.

### Runtime and integration demonstrations

- **Unity:** the project owner demonstrated a Unity 2021.3.45f1 run with 15 NPCs reporting 15/15 goals, 15/15 keys, and zero failures. The owner also confirmed a three-NPC demo in the Unity Editor, with the simulation stopping after all objectives were completed.
- **Godot:** the project owner demonstrated a running three-NPC sample. The documented typed bridge is currently 2D-oriented (Node2D / CharacterBody2D).
- **Native and managed components:** the repository includes C++17/native interfaces, C ABI work, C# integration paths, and automated tests. Passing tests apply to the tested contracts and environments; they do not certify every platform or deployment configuration.

These demonstrations establish activity in specific configurations. They are not universal production certifications or guarantees of performance on other machines and platforms.

### Automated evaluation

The project has added reproducible test and benchmark workflows, including a local Grand Challenge framework. Its purpose is to make evaluation inspectable, preserve raw results, compare baselines, and state limitations rather than hide them behind one composite score.

The initial local evaluation reported results across NPC behavior, Agent Brain runtime contracts, feedback transfer, Truth Verifier synthetic cases, and regression checks. Importantly, those results also exposed limitations: for example, the NPC comparison did not establish statistically significant overall superiority over the belief-only A* baseline, and the synthetic verifier results do not establish real-world truth accuracy.

See the [Grand Challenge protocol and initial report](https://github.com/Emadkoso/BURHAN/tree/research/burhan-grand-challenge-v1/challenge) and [Grand Challenge pull request](https://github.com/Emadkoso/BURHAN/pull/214) for the scope, methodology, results, and evidence boundaries. Independent blind replication remains a separate requirement; local success is not presented as independent validation.

### How to interpret the evidence

BURHAN's evidence should be read at three distinct levels:

- **Implemented:** code, interfaces, adapters, and documented subsystem behavior exist in the repository.
- **Demonstrated or tested:** a specific workflow, test suite, or owner-run environment exercised a defined scope.
- **Independently established:** an external party has reproduced a result under a transparent protocol.

These levels are not interchangeable. The project reports what has been exercised and identifies what remains unverified.

---

## Install

Requires Python 3.9+. The v2.0.0 GitHub source release can be installed directly from GitHub:

\`\`\`bash
python -m pip install "git+https://github.com/Emadkoso/BURHAN.git@main"
\`\`\`

The package is not published to PyPI.

## Run in seconds

\`\`\`bash
python -c "from burhan.quickstart import run_demo; print(run_demo())"
\`\`\`

Expected result:

\`\`\`text
BURHAN quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
\`\`\`

The quickstart runs locally, uses only the Python standard library, and requires no API key. It is a smoke demonstration—not the Spy Navigation benchmark and not a claim of 78/100 navigation performance.

## Use the NPC runtime

\`\`\`python
from burhan import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Adapt your game's structured observations to the NPC runtime.
# Inspect the returned command; your game remains the action executor.
\`\`\`

See [API Reference](docs/API_REFERENCE.md), [Architecture](docs/ARCHITECTURE.md), and [Known Limitations](docs/KNOWN_LIMITATIONS.md).

## MCP integration

BURHAN includes an experimental local MCP server that exposes selected PortableMemorySDK memory and evidence operations to MCP-compatible host applications. It uses stdio; the host application remains responsible for model inference and tool-call approval.

- **Setup and configuration:** [BURHAN MCP Server — installation, configuration, tools, and limitations](integrations/burhan-mcp/README.md)
- **Status:** automated stdio subprocess acceptance tests pass; real-client compatibility (including Claude Desktop and Cursor) has not yet been verified.

## Unity and Godot integrations

BURHAN includes implemented integration code and owner-demonstrated runtime samples for both engines:

- **Unity:** the repository includes a Unity package, bridge, existing-NPC sample, and portable C# tests. The owner-provided Unity 2021.3.45f1 screenshot shows a 15-NPC stress-test run reporting 15/15 goals, 15/15 keys, and zero failures.
- **Godot:** the repository includes a GDExtension and GDScript bridge; the documented typed bridge is currently 2D-oriented (Node2D / CharacterBody2D).

These are meaningful runtime demonstrations, not blanket production certifications. Clean Editor/Play Mode, exported-player, target-platform, native loading/fallback, and reproducible performance qualification must be checked for the exact release target. See [Unity onboarding](docs/UNITY_DEVELOPER_ONBOARDING.md), [Godot integration](docs/community/GODOT_EXISTING_NPC_TUTORIAL.md), and [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md).

## Truth Verifier: implemented scope and limits

The opt-in Truth Verifier evaluates a claim against evidence explicitly supplied by its adapter. It does not independently establish that a source is authentic or reliable.

### Implemented adapter scope

- **NPC:** cell_state.
- **Agent:** file_content.
- **Robot:** cell_state and obstacle_present, using normalized claim-scoped readings.

### Verdicts

- TRUE: supplied, supported evidence meets the adapter's support rule.
- FALSE: supplied, supported evidence contradicts the claim.
- UNKNOWN: evidence is missing, insufficient, low-confidence, unsupported, or ambiguous.

NPC and Agent return UNKNOWN when more than one observation shares the highest observed_sequence, even if tied observations agree. Robot evaluates all claim-scoped readings: agreement can support TRUE; disagreement returns UNKNOWN.

### Synthetic validation

The frozen Al-Mudarra'a regression matched all 400 expected verdicts (400/400), and all 7 scored subcases passed their predeclared gates. The post-fix timing-attack tie case returned UNKNOWN in 8/8 cases. A 30-case sample agreed 30/30 with one reviewer's judgments; 370/400 cases were not human-reviewed.

These are synthetic conformance results, not production accuracy, independent ground truth, or production certification. Week 6 runtime shadow evaluation remains pending, as does live GPT acceptance (skipped in CI when credentials are not configured).

### Out of scope

Compound partial-truth claims, context-shift detection, source authenticity, authority verification, and independent-consensus validation are not implemented by this verifier. Provenance checks origin/lineage conditions; semantic verification compares claims with supplied evidence. Source trust remains a separate concern.

## Known limitations and research boundaries

- Benchmark results are workload-specific. The reported synthetic Spy Navigation comparison (78/100 for BURHAN versus 62/100 for Smart A*) is not a general performance guarantee.
- Trust-calibration results are episode-level threshold outcomes, not a universal source-trust accuracy score.
- Live-LLM acceptance and real-hardware safety certification have not been established.
- Python, C#, native, and engine-specific paths have different implementation and validation scopes.
- A passing local test suite does not establish broad generalization, independent replication, formal verification, or production readiness.

The project treats these boundaries as part of its engineering record. A limitation documented clearly is not a result to conceal; it is a defined target for further verification.

## Covenant reference implementation status

\`burhan/covenant.py\` is a **partial Python reference implementation**, not the completed Covenant ABI or a production execution-control system. It records observations and decision proposals, checks configured provenance conditions, and can persist audit-event metadata through the optional \`SQLiteAuditStore\`.

A returned \`ALLOW\` verdict means only that the configured provenance checks passed for that proposal. It does **not** establish semantic truth, calibrated trust, action safety, policy compliance beyond the checks actually implemented, or authorization to execute the action. The host application remains responsible for its own validation and execution controls.

SQLite persistence and hash-chain verification after reopening are implemented, with database triggers blocking ordinary updates/deletes. This is not tamper-proof: a party able to alter the database schema or replace the database can rewrite local history. Full payload persistence, kernel-state restoration and deterministic replay are not implemented. External signed checkpoints, the complete Decision/Safety/Trust/Tabayyun contracts, a stable C ABI, and an enforced host execution gateway are also not implemented. Do not treat this reference implementation as a completed tamper-proof audit system.

## Licensing and rights status

The root project and Python package declare MIT for project-owned material. The Unity package has a separate proprietary notice whose relationship to root MIT and historical grants remains under review. Third-party components and separately noticed files retain their own terms. See [Rights Audit](docs/RIGHTS_AUDIT.md) before redistribution or commercial commitments.

---

## Project position

BURHAN should be evaluated as an attempt to build **reusable cognitive infrastructure**, not merely as a game feature, a prompt wrapper, or a standalone language model.

Its engineering significance lies in the attempt to connect memory, beliefs, evidence, decisions, external execution, and feedback through inspectable software components—and to carry that architectural direction across more than one application domain.

Whether this approach produces measurable advantages over simpler or existing systems must be established subsystem by subsystem and through independent replication. The ambition is architectural; the evidence is reported with explicit scope.
