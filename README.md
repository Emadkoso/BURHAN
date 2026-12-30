# BURHAN

<div align="center">

**Evidence-aware cognitive infrastructure for software agents and game NPCs.**

Build systems that preserve evidence, make bounded decisions, and leave an inspectable record — while the host application keeps control of execution.

[Core](#1-burhan-core) · [NPC Brain](#2-burhan-npc-brain-for-unity) · [Policy Gate](#3-burhan-policy-gate) · [Architecture](#how-the-products-fit-together) · [Documentation](#documentation)

</div>

---

## What is BURHAN?

BURHAN is a repository of related, locally runnable AI infrastructure. It currently exposes three distinct product surfaces:

| Product | Purpose | Primary entry point |
|---|---|---|
| **BURHAN Core** | Cognitive runtime, evidence handling, memory, retrieval, and agent integration primitives. | [`burhan/`](burhan/) · [Core quickstart](docs/PORTABLE_MEMORY_SDK_QUICKSTART.md) |
| **BURHAN NPC Brain** | A bounded decision layer for game NPCs, including a Unity package. | [Unity package](burhan/bridges/unity/SentienceCognitiveAI/) |
| **BURHAN Policy Gate** | A local HTTP decision gate that evaluates structured claims and evidence against configured policy and records decision receipts. | [Policy Gate guide](burhan_policy_gate/README.md) |

These are separate integration paths, not a single automatically deployed service. They share selected evidence and decision components, but each has its own runtime, installation path, validation scope, and limitations.

## 1. BURHAN Core

BURHAN Core provides the repository's broader cognitive and evidence-oriented runtime capabilities.

**What it includes**
- Structured evidence and provenance-aware assessment.
- Persistent and temporal memory components, with explicit correction and supersession paths.
- Retrieval and bounded context construction.
- Agent-runtime and integration primitives that can wrap a model supplied by the host application.
- Audit-oriented records and decision metadata.

**Important boundary:** BURHAN Core is not a foundation model and does not replace the model/provider chosen by the host. Evidence assessment operates on supplied inputs and configured trust rules; it is not an independent truth oracle or universal source-authentication service.

**Start locally**

From the repository root:

```bash
python -m pip install .
python -m scripts.portable_memory_sdk_demo
```

The demo is local and uses deterministic mock callables; it does not require a paid model API key. For the SDK contract and trust boundaries, see the [Portable Memory SDK Quickstart](docs/PORTABLE_MEMORY_SDK_QUICKSTART.md).

Useful references: [Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API_REFERENCE.md) · [Python Quickstart](docs/PYTHON_QUICKSTART.md)

## 2. BURHAN NPC Brain for Unity

BURHAN NPC Brain supplies a bounded cognitive decision layer for game-controlled NPCs. It processes structured observations and returns decisions or commands; the game remains authoritative for movement, physics, collision, animation, permissions, and action execution.

<details>
<summary><strong>Unity package facts and integration boundary</strong></summary>

- **UPM package:** `com.entity8.sentience-cognitive-ai`
- **Package metadata version:** `2.0.0`
- **Declared Unity baseline:** `2021.3`
- **Managed path:** the C# `NPCBrain` path does not require the native plugin.
- **Native bridge:** the package currently contains a Linux x86_64 native library. Native Windows and macOS support are not included in the audited package tree.
- **Owner-confirmed demo:** the six-NPC acceptance scene was manually run; all six NPCs reached their objectives. This is owner-confirmed evidence for that tested project, not a platform-wide certification.
- **Player builds:** owner-confirmed Windows and Linux x86_64 builds are documented; a completed build is not proof that the exported player was launched and runtime-tested.

</details>

**Install for evaluation**

In Unity Package Manager, use **Add package from git URL**:

```text
https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main
```

This tracks the mutable `main` branch. It is suitable for evaluation, not a reproducible production pin. The package does not currently have a dedicated immutable Unity release tag and verified package archive.

Start with the [Unity package README](burhan/bridges/unity/SentienceCognitiveAI/README.md), then see [Installation](burhan/bridges/unity/SentienceCognitiveAI/Documentation~/INSTALLATION.md), [API](burhan/bridges/unity/SentienceCognitiveAI/Documentation~/API.md), and [Release Readiness](burhan/bridges/unity/SentienceCognitiveAI/Documentation~/RELEASE_READINESS.md).

## 3. BURHAN Policy Gate

Policy Gate is a local HTTP adapter for deterministic checks over structured claims, evidence, and configured policy. It connects the repository's Warrant, EBI, GATE, and UDT components and stores replay-oriented decision receipts.

**Current service surface**
- Local HTTP service and browser-based demo.
- Four versioned policy packs: `refunds`, `legal_compliance`, `medical_research`, and `custom`.
- Endpoints for health, domain discovery, decisions, demo scenarios, and receipt retrieval.
- Separate evidence-issuer and receipt-signing secrets.
- SQLite WAL receipt storage and HMAC-SHA256 receipt signatures.

**Start locally**

From the repository root, configure distinct secrets and run the service:

```bash
export PYTHONPATH="$PWD/burhan_policy_gate:$PWD"
export BURHAN_ATTESTATION_SECRET='replace-with-a-random-secret-of-at-least-32-bytes'
export BURHAN_EVIDENCE_ISSUER_KEYS_JSON='{"local-demo-issuer":"replace-with-a-separate-issuer-secret"}'
python -m policy_gate.server
```

Open `http://127.0.0.1:8080/`. Keep real secrets out of source control and request JSON. The full guide documents Docker, API payload requirements, key handling, receipt verification, and test commands: [Policy Gate README](burhan_policy_gate/README.md).

**Scope limits:** the demo uses synthetic fixtures; it does not validate real legal, medical, merchant, or research claims. The service does not execute refunds or other consequential actions. HMAC is shared-secret authentication, not asymmetric public-key verification. Independent external checkpoint retention and deployment-specific security hardening remain host/deployment responsibilities. The legal and medical packs are not legal or medical advice.

## How the products fit together

The repository shares selected evidence and decision infrastructure, but the product surfaces have different responsibilities:

```text
                         BURHAN
                            |
          +-----------------+-----------------+
          |                 |                 |
      Core Runtime       NPC Brain        Policy Gate
          |                 |                 |
  Memory, evidence,    Game observations   Structured claims,
  retrieval, agent     -> bounded decision -> policy evaluation
  integration          -> host executes     -> receipt / trace
          |                 |                 |
          +--------- shared evidence --------+
                    and decision components

  The host application remains responsible for authorization,
  external side effects, and execution of consequential actions.
```

Do not assume that installing one product automatically installs or enables the others.

## Validation and evidence

BURHAN keeps implementation, automated tests, CI, and owner-demonstrated runtime evidence as separate categories.

| Area | Evidence currently documented | What it does not establish |
|---|---|---|
| Core / Python | Python package build/install checks and focused automated test suites are maintained in CI. | Validation of every environment, workload, or model provider. |
| NPC Brain / Unity | Package metadata and native artifacts have CI audits; owner-confirmed Unity Editor demo and Windows/Linux player builds are documented. | Native bridge support on Windows/macOS, Linux Unity native runtime, or successful launch of every exported player. |
| Policy Gate | Dedicated policy-gate tests and product-isolated CI workflow are present. | Regulatory certification, independent security certification, or correctness of arbitrary real-world claims. |

Relevant workflows: [Policy Gate CI](.github/workflows/policy-gate-ci.yml) · [NPC Brain Product CI](.github/workflows/npc-brain-product-ci.yml) · [Product-isolated CI](.github/workflows/product-isolated-ci.yml) · [Unity Package Audit](.github/workflows/unity-package-audit.yml).

A passing workflow applies only to the commit and jobs that actually ran. Skipped jobs are not passes. A CI build is not equivalent to an editor session, Play Mode run, exported-player runtime test, or production certification.

## Compatibility and known boundaries

- **Python:** the project metadata requires Python 3.9 or newer. Optional features may have additional dependencies.
- **Unity:** the package declares Unity 2021.3 as its baseline. Do not infer support for every later editor version or target platform.
- **Native Unity bridge:** Linux x86_64 artifact is present; native Windows and macOS artifacts are not included in the audited package tree. The managed C# NPCBrain path is separate.
- **Godot and Unreal:** repository/community integration material is not a claim of full official runtime support. Check the [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md).
- **Evidence and trust:** provenance, authorization, and truth are distinct. A signed or attested input does not by itself prove that its contents are true or that its issuer is authoritative.
- **Commercial readiness:** technical functionality does not itself establish complete rights clearance, a commercial license grant, a support SLA, or production deployment readiness. Review the applicable package license and [Rights Audit](docs/RIGHTS_AUDIT.md) before making commercial commitments.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — system boundaries and product relationships.
- [Project Status](docs/PROJECT_STATUS.md) — dated evidence snapshot (2026-12-20); check its date before treating it as current.
- [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md) — platform and engine support boundaries.
- [Known Limitations](docs/KNOWN_LIMITATIONS.md) — limitations and unverified work.
- [Repository Map](docs/REPOSITORY_MAP.md) — directory navigation.
- [Core SDK Quickstart](docs/PORTABLE_MEMORY_SDK_QUICKSTART.md).
- [Unity package documentation](burhan/bridges/unity/SentienceCognitiveAI/README.md).
- [Policy Gate documentation](burhan_policy_gate/README.md).
- [Release inventory](https://github.com/Emadkoso/BURHAN/releases).

---

<div align="center">

**BURHAN** · Evidence-aware decisions. Inspectable boundaries. Host-controlled execution.

</div>
