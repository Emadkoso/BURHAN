# SENTIENCE Evaluator Guide

**Purpose:** a short, local, reproducible technical evaluation of the Python SDK and native C++17 core. This is an evaluation artifact, not a production certification or a commercial license.

## Requirements

- Linux x86_64 with a C++17 compiler and GNU Make for the native shared-library build.
- Python 3.9+.
- No hosted LLM, model API key, or network service is required by the demo.
- Optional Python dependencies are not required for the demo.

## Five-minute path

From the repository root:

```sh
python -m pip install -e .
python -m sentience.evaluator_demo
```

Or build the packaged evaluation bundle:

```sh
make release-eval
```

The bundle is written under `dist/eval/`; the tarball is `dist/sentience-eval-<version>.tar.gz`. The build compiles the C++17 library and includes the Python evaluation runtime, demo, API guide, and notices. This is a public evaluation bundle containing Python source; it is **not** a binary-only commercial SDK.

## What the demo verifies

1. **Deception filtering:** a sign's claim is registered and then contradicted by a direct hazard observation; the source's trust score falls and the contradiction counter increments.
2. **Temporal memory:** TII Schema v3 records a state transition with before/after values and logical tick/sequence metadata.
3. **Decision and audit trail:** TII records a selected option and an execution record with an explicit verification callback. The sample action is a no-op demonstration; it does not control a game entity.

The demo asserts these outcomes at runtime and exits non-zero if a check fails. It does not measure game FPS, prove universal truth detection, or establish production safety.

## Native library

The bundle includes `libsentience_core.so` built by `make -C sentience/core/native`. Its presence proves that the build command produced a library on the build host; it does not prove Unity/Godot runtime compatibility or provenance of any pre-existing bundled binary. The evaluation build compiles from the checked-out C++ sources.

## Evidence boundaries

- NPC Brain's core decision path is local and does not require a hosted LLM.
- The host game remains responsible for validating and executing proposed actions.
- Performance results must be read with their workload and environment in [the performance report](docs/PERFORMANCE_SCALABILITY_REPORT.md).
- Commercial distribution remains blocked on the rights/provenance audit and legal review. See [IP Audit](IP_AUDIT_CLEANUP.md), [Rights Audit](docs/RIGHTS_AUDIT.md), and [LICENSE-COMMERCIAL.md).
