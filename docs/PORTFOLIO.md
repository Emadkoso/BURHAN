# BURHAN (v2.0.0)

**Evidence-aware cognitive infrastructure for agents, game NPCs, and policy-controlled applications.**

BURHAN is a collection of local-first runtimes, evidence and decision engines, application adapters, and research prototypes. It is not one monolithic runtime: components have distinct interfaces, maturity levels, validation evidence, and deployment boundaries. Host applications retain control of authorization and consequential action execution.

[Products](#products) · [Engines](#engines-and-foundation-systems) · [Integrations](#applications-and-integrations) · [Research](#research-projects) · [Distribution](#distribution-and-packages) · [Evidence](#status-and-evidence)

## Portfolio at a glance

| Portfolio area | What it contains |
|---|---|
| Products | BURHAN Core, Universal Agent Brain, NPC Brain, Policy Gate |
| Decision and evidence foundation | AL-MIZAN, Warrant, EBI, GATE, UDT, KAE, TII, CEI |
| Agent and governance capabilities | Multi-Agent Governance, evidence pipeline, semantic reasoning, discovery |
| Application integrations | Unity, Godot, Unreal source integration, MCP, Sentience GPT, Mobile Web Chat |
| Research | Robotics simulation/benchmarks, CIM, Discovery research, QMS-METHQAL, Truth Evaluation |
| Distribution | Python package, C++17 native core, standalone Linux/Windows x86_64 bundles |

These are portfolio groupings, not a claim that every component is installed together or shares one production deployment.

## Products

### BURHAN Core

The broader Python and native foundation: memory, evidence handling, retrieval, decision primitives, and integration interfaces. Python is the primary package interface; the C++17 native core is a separate native component and does not compile every Python subsystem into C++.

- Entry points: [Python package](../burhan/) · [native core](../sentience/core/native/) · [architecture](../docs/ARCHITECTURE.md)
- Start: [Python quickstart](../docs/PYTHON_QUICKSTART.md) · [Portable Memory SDK quickstart](../docs/PORTABLE_MEMORY_SDK_QUICKSTART.md)
- Evidence: package/build checks and focused automated tests run in CI. These do not establish correctness for every workload, provider, or deployment.
- Boundary: BURHAN Core is infrastructure, not a foundation model or an autonomous executor.

### Universal Agent Brain

Provider-neutral middleware around a model supplied by the host application. It adds TII-backed memory, contextual retrieval, bounded tool orchestration, allowlists, approval controls, persistence snapshots, and auditable tool/agent records.

- Entry point: [Universal Agent Brain](../burhan/universal_agent.py) · [Architecture](../docs/ARCHITECTURE.md) · [Project Status](../docs/PROJECT_STATUS.md)
- Integration example: [Sentience GPT local prototype](../apps/sentience_gpt/README.md)
- Evidence: deterministic runtime tests and a bounded live-model pilot are documented in [Project Status](../docs/PROJECT_STATUS.md).
- Boundary: it is not itself an LLM, does not train model weights, and does not prove broad reasoning improvement. The host supplies the model and remains responsible for identity, permissions, and external side effects.

### NPC Brain

A local decision runtime for game-controlled non-player characters. It consumes structured observations and returns bounded decisions or action requests with lifecycle/feedback metadata. The game owns movement, physics, collision, animation, permissions, and action execution.

- Entry point: [NPC Brain runtime](../burhan/brain.py) · [Unity package](../burhan/bridges/unity/SentienceCognitiveAI/)
- Evidence: automated Python/native/C# checks exist; a Unity Editor demo and selected player builds are owner-demonstrated/documented. See [Unity release readiness](../burhan/bridges/unity/SentienceCognitiveAI/Documentation~/RELEASE_READINESS.md).
- Boundary: a library build or portable C# test is not proof of successful runtime operation in every Editor, Player, operating system, or architecture.

### Policy Gate

A local HTTP adapter for structured claims, evidence, and configured policy. It composes Warrant, EBI, GATE, and UDT interfaces, and stores replay-oriented decision receipts.

- Entry point and run instructions: [Policy Gate README](../burhan_policy_gate/README.md)
- Includes versioned policy packs for refunds, legal/compliance, medical-research evidence, and custom domains.
- Evidence: standard-library integration/unit tests and product-isolated CI.
- Boundary: synthetic demo fixtures do not validate real-world legal, medical, merchant, or research claims. It does not execute refunds or other consequential actions. HMAC receipts are shared-secret authentication, not public-key signatures or regulatory certification.

## Engines and foundation systems

The following are reusable subsystems and contracts. They are not all independent products or separately deployable services.

| Component | Role and relationship | Evidence / maturity boundary |
|---|---|---|
| **AL-MIZAN** | Evidence-aware assessment and decision policy used by selected BURHAN paths to evaluate supplied evidence under configured thresholds. | Implemented policy logic and tests exist. It is not an autonomous source authenticator or objective truth oracle. |
| **Warrant** | Evaluates structured premises, evidence attestations, issuer trust, and warrant outcomes; used by Policy Gate and other evidence workflows. | Implemented engine and tests; trust depends on configured anchors and supplied evidence. Attestation/provenance is not truth. |
| **EBI** | Epistemic Boundary Interface: explicit boundary transitions for uncertainty, conflict, and claim-state handling. | Versioned implementation and tests exist; live-model experiments are bounded evaluations, not universal validation. |
| **GATE** | Policy/action gate that applies configured requirements and fail-closed outcomes to structured inputs. | Implemented interfaces and tests; it does not authorize or execute actions on behalf of the host. |
| **UDT** | Universal Decision Trace: structured event/replay contract for recording decision transitions and supporting audit/replay. | Implemented trace/replay components and tests; hash chaining alone cannot prove that a tail was not removed without an independently retained checkpoint. |
| **KAE** | Knowledge Accountability Engine: signed evidence/claim ledger, trust-store checks, revocation, and integrity-linked records. | Implemented Python component and tests; validity depends on key custody, trust-store provisioning, and deployment controls. |
| **TII** | Temporal Information Infrastructure: time-aware memory/fact lifecycle, including correction and supersession. | Implemented bounded ledger and persistence paths; not an unlimited archive or distributed transaction system. |
| **CEI** | Complementary evidence/integration layer that adds selected issuer/evidence workflows without replacing core engines. | Additive implementation and tests; scope is limited to documented adapters. |
| **Multi-Agent Governance** | Coordination and governance primitives for multiple agents, including role/decision controls and inspectable coordination records. | Source and automated tests are present; do not infer distributed consensus, production orchestration, or adversarial security certification. |
| **Evidence Pipeline** | Connects evidence intake, assessment, selection, and citation/trace output for agent workflows. | Implemented pipeline and evaluation coverage; measured results apply only to the documented datasets and protocols. |
| **Semantic Reasoning** | Structured semantic/reasoning utilities used by selected runtime paths. | Repository implementation and tests; no claim of general human-level reasoning. |

Useful source locations: [Warrant](../burhan_warrant/) · [EBI](../ebi_v01/) · [GATE](../gate_v01/) · [UDT](../udt_v01/) · [KAE](../burhan/kae_evidence_kernel.py) · [TII](../burhan/tii.py) · [CEI](../burhan/cei/) · [Multi-Agent Governance](../burhan/multi_agent_governance.py) · [Evidence Pipeline](../burhan/evidence_pipeline.py) · [Semantic Reasoning](../burhan/semantic_reasoning.py) · [AL-MIZAN](../burhan/al_mizan.py).

## Applications and integrations

| Project | Function | Status and limitations |
|---|---|---|
| **Unity** | Officially supported game-engine integration for NPC Brain, with managed C# runtime, optional native bridge, package documentation, and samples. | Unity 2021.3 baseline; package metadata 2.0.0. Owner-demonstrated Editor scenario and selected build evidence are documented. Native bridge artifact is Linux x86_64 only; managed C# and native plugin are distinct. Linux native Editor/Player runtime qualification remains separate. |
| **Godot** | Godot 4 GDExtension and GDScript bridge over the versioned Universal NPC Adapter contract. Current bridge is 2D-oriented and delegates actions to the game's executor. | Source and demo material exist; an owner-demonstrated Godot 4 scenario is documented. Do not describe it as officially supported or infer 3D/runtime coverage beyond the documented bridge. |
| **Unreal Engine 5** | Community plugin source with C++ components and an adapter contract for existing actors/controllers. | Source-only, community-maintained, not officially supported, and not runtime-verified in Unreal Editor. Unity is the only officially supported engine. |
| **MCP Server** | Local stdio/HTTP integration exposing selected BURHAN memory and evidence operations to MCP-capable hosts. | Implementation and focused tests exist. Deployment isolation, credentials, persistent volumes, and host approval controls remain operator responsibilities; no universal client compatibility claim. See [MCP integration](../integrations/burhan-mcp/README.md). |
| **Sentience GPT** | Local single-user chat prototype that wraps a host-provided model with Universal Agent Brain and persistent TII memory. | Local prototype, not a hosted multi-user service. Authentication, deployment hardening, and operational controls are not production-qualified. See [Sentience GPT](../apps/sentience_gpt/README.md). |
| **Mobile Web Chat** | Single-user mobile web front end for Agent Brain with a provider integration. | Prototype; browser-side memory snapshot and single-user design impose data-loss and deployment limitations. Not a production multi-user service. See [Mobile Web Chat](../mobile_web/README.md). |
| **Robotics simulation** | Offline grid/agent simulations and benchmark harnesses for the native NPC decision core. | Software simulation only; no physical-robot, ROS 2/Nav2, sensor, hardware, or safety certification. See [Robotics benchmark](../benchmarks/robotics/README.md). |

### Integration boundary

The intended flow is that BURHAN proposes or evaluates decisions while the host application retains authority over real-world or game-world actions.

```mermaid
flowchart TB
    H[Host application / game]
    subgraph B[BURHAN]
      C[Core runtimes]
      N[NPC Brain]
      A[Universal Agent Brain]
      P[Policy Gate]
      subgraph E[Evidence and decision systems]
        W[Warrant]
        I[EBI]
        G[GATE]
        U[UDT]
        K[KAE]
        T[TII]
        M[AL-MIZAN]
      end
      X[Adapters: Unity / Godot / Unreal source / MCP / Web]
    end
    L[Host model provider]
    R[Host-owned action executor]
    H --> N
    H --> A
    H --> P
    L --> A
    N --> E
    A --> T
    A --> X
    P --> W
    P --> I
    P --> G
    P --> U
    W --> K
    G --> U
    M --> E
    X --> H
    N --> R
    P --> R
    R --> H
```

This is a conceptual portfolio map, not a statement that all components are called on every request or are deployed as one process. The host must validate, authorize, and execute consequential actions.

## Research projects

Research projects and benchmark results are intentionally separated from supported product claims.

| Project | Purpose | Current evidence and limits |
|---|---|---|
| **Robotics** | Reproducible offline warehouse-grid and ambiguous-corridor evaluation of the native NPC core. | Automated simulation benchmark; results are workload-specific. The documented v1.1 suite includes 540 episodes. It is not physical robotics or safety certification. Some ablation results do not establish incremental benefit from every subsystem. |
| **CIM** | Cascading Imbalance Model: experimental reconstruction and synthetic episode benchmark for studying coupled state dynamics and reset-memory hypotheses. | Research prototype. The repository explicitly does not claim recovery of original pilot code, validated scientific law, empirical superiority, or causal identification. See [CIM research README](../research/cim/README.md). |
| **Discovery** | Discovery-oriented utilities for identifying candidate relationships/patterns and supporting evidence exploration. | Experimental/implementation-level capability; no general-purpose autonomous scientific discovery or causal proof claim. See [source](../burhan/discovery.py). |
| **QMS-METHQAL** | Quality/methodology assessment utilities for structured methodological evaluation. | Repository implementation and tests/evaluation artifacts; not a certified quality-management standard or external accreditation. See [source](../burhan/qms_methqal.py). |
| **Truth Evaluation** | Evaluation workflows and fixtures for testing truth/evidence handling and related decision behavior. | Automated evaluation infrastructure; outcomes are bounded by test fixtures and protocols. It does not establish a universal truth-verification service. See [truth components](../burhan/truth/) and [Truth Evaluation CI](../.github/workflows/truth-evaluation-ci.yml). |
| **Invariant Candidates** | Research collection of candidate invariants and evaluation material. | Exploratory research; candidate invariants require independent formalization and validation before operational claims. See [research directory](../research/invariant_candidates/). |
| **Knowledge Accountability** | Research and implementation material around accountable knowledge/evidence handling. | Research/engineering work; no claim of external certification. See [research directory](../research/knowledge-accountability/). |
| **Purpose-Bound Disclosure** | Research on disclosure decisions constrained by purpose and context. | Research prototype; no claim of legal compliance or universal privacy-policy enforcement. See [research directory](../research/purpose_bound_disclosure/). |
| **Semantic Compiler** | Experimental semantic transformation/compilation work. | Research/experimental source; not a general-purpose production compiler. See [research directory](../research/semantic_compiler/). |

## Distribution and packages

### Python package and native core

The Python package is the primary developer interface. A separate C++17 native core exposes a native ABI used by selected runtime/integration paths. The native core is not a compiled replacement for every Python subsystem.

- [Python package](../burhan/) · [Native C++ source](../sentience/core/native/) · [Build and install documentation](../docs/PYTHON_QUICKSTART.md)
- Automated checks cover selected package, ABI, install, and smoke-test contracts; they do not certify every integration or runtime target.

### Standalone bundles

The repository contains a platform-specific standalone bundle workflow/documentation for:

- Linux x86_64: `libsentience_core.so`
- Windows x86_64: `sentience_core.dll`
- Python 3.9+ installer path, bundled wheel, native library, manifest, and SHA-256 checksums.

See [Standalone Core Bundles](../release/standalone/README.md). macOS is not included. A documented packaging workflow or successful bundle validation is not proof that every subsystem or engine integration is included. Check the [GitHub Releases page](https://github.com/Emadkoso/BURHAN/releases) for actual published release assets; do not assume that documentation alone means a bundle has been published.

### Unity package

- Package: `com.entity8.sentience-cognitive-ai`
- Metadata version: `2.0.0`
- Declared Unity baseline: `2021.3`
- [Package README](../burhan/bridges/unity/SentienceCognitiveAI/README.md) · [Installation](../burhan/bridges/unity/SentienceCognitiveAI/Documentation~/INSTALLATION.md) · [API](../burhan/bridges/unity/SentienceCognitiveAI/Documentation~/API.md) · [Release readiness](../burhan/bridges/unity/SentienceCognitiveAI/Documentation~/RELEASE_READINESS.md)

The managed C# path does not require the native plugin. The native bridge currently has a Linux x86_64 artifact only; do not infer native Windows or macOS support.

## Status and evidence

The labels below are deliberately distinct:

- **Implemented** — source implementation exists; this alone does not imply validation.
- **Automated tests passing** — specified automated tests or CI jobs passed for the reported commit and scope.
- **Owner-demonstrated** — the repository owner reports a manual demonstration; it is not independent certification.
- **Experimental / Research prototype** — exploratory implementation or evaluation, with open validation questions.
- **Source-only** — integration source exists, but no supported compiled/runtime package is established.
- **Not runtime-verified** — the relevant target runtime has not been demonstrated by the available evidence.
- **Distribution available** — a published, retrievable artifact exists. A workflow or directory alone is not sufficient.

| Area | Implementation | Automated evidence | Runtime / distribution evidence | Open boundary |
|---|---|---|---|---|
| Core / Python | Implemented | Package and focused CI tests | Local quickstarts | No universal workload/provider qualification |
| Universal Agent Brain | Implemented | Runtime and persistence tests; bounded live pilot documented | Local integrations | Not a foundation model; no broad causal efficacy claim |
| NPC Brain | Implemented | Python/native and portable C# tests | Unity owner-demonstrated Editor scenario | Editor/Player/native qualification is version/platform-specific |
| Unity integration | Implemented | Package audit and portable tests | Owner-demonstrated; selected builds documented | Linux native runtime qualification remains open; managed/native paths differ |
| Godot integration | Implemented source | Source/build/test evidence as documented | Owner-demonstrated sample | Not officially supported; 2D bridge; version/platform-specific runtime scope |
| Unreal integration | Source-only | No in-engine verification recorded | Not runtime-verified | Community-maintained, not officially supported |
| Policy Gate | Implemented | Unit/integration and product-isolated CI | Local HTTP service/demo | No external security/regulatory certification; no real-world claim validation |
| MCP | Implemented | Focused tests | Local integration path | Deployment isolation and client-specific compatibility remain host responsibilities |
| Sentience GPT / Mobile Web | Implemented prototypes | Local app tests as documented | Local/single-user use | Not production multi-user hosted services |
| Robotics | Implemented simulation | Reproducible offline benchmark | Simulation only | No physical hardware or robotics safety validation |
| CIM / Discovery / QMS / Truth Evaluation | Experimental or research | Project-specific tests/evaluations | No standalone commercial distribution claim | Results are protocol- and dataset-bounded |
| Standalone bundles | Packaging workflow documented | Workflow checks selected install/native smoke paths | Check Releases for published artifacts | Linux/Windows x86_64 only; do not infer macOS or all-subsystem coverage |

## Documentation and navigation

- [Architecture](../docs/ARCHITECTURE.md)
- [Project Status](../docs/PROJECT_STATUS.md) — dated evidence snapshot; check its date before treating it as current.
- [Product Truth and Sales Brief](../docs/PRODUCT_TRUTH_AND_SALES_BRIEF.md)
- [Compatibility Matrix](../docs/COMPATIBILITY_MATRIX.md)
- [Known Limitations](../docs/KNOWN_LIMITATIONS.md)
- [Repository Map](../docs/REPOSITORY_MAP.md)
- [API Reference](../docs/API_REFERENCE.md)
- [Python Quickstart](../docs/PYTHON_QUICKSTART.md)
- [Portable Memory SDK Quickstart](../docs/PORTABLE_MEMORY_SDK_QUICKSTART.md)
- [Unity package documentation](../burhan/bridges/unity/SentienceCognitiveAI/README.md)
- [Godot bridge](../burhan/community/godot/SentienceGDExtension/README.md)
- [Unreal source integration](../burhan/community/unreal/SentienceUE5/README.md)
- [MCP integration](../integrations/burhan-mcp/README.md)
- [Policy Gate](../burhan_policy_gate/README.md)
- [Standalone bundles](../release/standalone/README.md)
- [Research and benchmark directory](../research/)
- [GitHub Releases](https://github.com/Emadkoso/BURHAN/releases)

## Trust and deployment boundaries

Provenance, trust, and truth are different properties. A signature or issuer attestation can establish that a record was produced under a particular key; it does not establish that the claim is true. Evidence engines evaluate supplied inputs under configured trust rules and policies.

BURHAN components generally return decisions, evidence states, or proposed actions. The host application remains responsible for identity, authorization, permissions, validation, execution, and external side effects. Passing tests or a local demo is not a security audit, legal clearance, commercial license grant, support SLA, or production deployment certification.

---

**BURHAN** · Evidence-aware decisions · Inspectable boundaries · Host-controlled execution
