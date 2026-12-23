# BURHAN Developer Platform

**Status:** developer-platform foundation. This document describes interfaces
that exist today and separates them from integrations that still require work.

BURHAN is a model-independent cognitive runtime and evidence-oriented toolkit.
It is not a foundation model. Applications supply their own model, identity,
authorization, tools, and execution environment.

## 1. Start in under a minute

Requirements: Python 3.9+ and pip. The Python quickstart is local and does not
need an API key or a paid model provider.

Install:

    python -m pip install "git+https://github.com/Emadkoso/BURHAN.git@main"

Run the offline demo:

    burhan demo

Inspect the installation:

    burhan doctor

For automation:

    burhan doctor --json

The doctor command reports package version, Python runtime, operating platform,
optional native-core availability, and the quickstart result. A missing native
library is reported as optional; it does not invalidate the pure-Python runtime.
A passing doctor command is a local smoke check, not application certification.

If the command is not found, use:

    python -m burhan.cli doctor

## 2. Choose the runtime surface

| Surface | Use it for | Current boundary |
|---|---|---|
| Python NPCBrain | Local game-agent decisions from structured observations | Host game validates and executes commands |
| UniversalAgentBrain / AgentBrain | Provider-neutral memory and bounded tool orchestration | Host supplies model callable, tools, identity, approvals, and execution |
| PortableMemorySDK | Persistent fact lifecycle, recall, corrections, and audit-oriented operations | Does not replace a model or authenticate users |
| Native C++17 NPC core | Native NPC stepping through C ABI / Python bridge | Not every Python cognitive subsystem is compiled into C++ |
| Unity bridge | Unity NPC integration | Demo evidence is not blanket Editor/export qualification |
| Godot bridge | Current documented 2D-oriented integration | Exact version/export qualification remains; typed 3D support is not established |
| BURHAN MCP | Selected memory/evidence operations for an MCP host | Experimental; real MCP client interoperability is not yet verified |

Use the compatibility matrix to confirm evidence for the exact target.

## 3. Agent Brain: host supplies the model

The existing host-managed pattern is:

    from burhan import UniversalAgentBrain

    def model_callable(messages):
        # Call the model provider selected by your application.
        # Keep credentials and provider policy in the host application.
        return "A response produced by your configured model"

    brain = UniversalAgentBrain(model_callable, persistence_path="agent-memory.json")
    result = brain.run("Summarize the current project state.")
    print(result)

The callable is an interface illustration, not a model implementation. Use
the API reference for the exact provider adapter and message contract. Never
put provider credentials in source control or untrusted memory.

The host authenticates principals, authorizes memory access, owns approval UX,
validates tool arguments, and executes external side effects. A model response
or stored goal is not proof that a task was completed.

## 4. NPC Brain: host owns the world and actions

NPC Brain consumes WorldObservation and returns NPCCommand. The host maps its
world state into the documented observation contract, validates commands
against current permissions and state, executes through one authoritative
controller, and reports the actual terminal outcome.

    from burhan import NPCBrain
    brain = NPCBrain(ticks_per_game_day=86400, seed=0)

The constructor alone does not create a game adapter or execute movement.

## 5. Standalone native bundles

Current bundle targets:
- Linux x86_64: libsentience_core.so
- Windows x86_64: sentience_core.dll

Each CI bundle includes the pure-Python wheel, matching native NPC library,
installer, license notices, manifest, and SHA-256 checksums. The workflow runs
native C ABI tests, installs in a clean virtual environment, checks native
loading, and runs the offline quickstart.

These are developer/evaluation bundles. They do not mean every subsystem is
native, macOS is supported, or all integrations are production-ready. See
[Standalone Core Bundles](../release/standalone/README.md).

## 6. Trust, memory, and evidence boundaries
- Provenance, trust, and truth are separate concepts.
- A source label or host-provided verified flag is metadata/attestation, not proof.
- Contradictory or insufficient evidence must remain distinguishable from a supported conclusion.
- Model output, retrieved content, and tool results are untrusted until host policy accepts them.
- The host owns identity, authorization, secrets, approvals, external actions, storage, and tenant isolation.
- A proposed decision is not an executed action; only the host reports the actual outcome.

## 7. Compatibility and qualification

Use these references as the developer onboarding path:
1. [API Reference](API_REFERENCE.md) — Python interfaces and data contracts.
2. [Architecture](ARCHITECTURE.md) — component boundaries and execution ownership.
3. [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — implementation and evidence scope.
4. [Production Integration](PRODUCTION_INTEGRATION.md) — host adapter requirements.
5. [Known Limitations](KNOWN_LIMITATIONS.md) — unsupported and incomplete paths.
6. [Project Status](PROJECT_STATUS.md) — canonical evidence baseline.

Qualification applies only to the exact OS, architecture, Python, engine, compiler,
and artifact that passed its declared tests. Do not infer macOS, Godot 3D, Unreal
runtime, robotics hardware, or Unity exported-player support from source presence.

## 8. Current non-goals

This foundation does not introduce hosted control plane, user accounts, remote
multi-tenant memory service, cloud synchronization, billing, public API service,
or a new model provider. Those require separate threat models and operations.