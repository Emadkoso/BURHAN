# BURHAN Repository Map

**Purpose:** navigation guide for the current repository layout. This document describes where work is organized; it does not redefine component APIs, support status, licensing, or validation claims.

## Canonical entry points

- [`README.md`](../README.md) — public project overview and installation quickstart.
- [`docs/PROJECT_STATUS.md`](PROJECT_STATUS.md) — current evidence baseline and support boundaries.
- [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) — logical system architecture.
- [`docs/README.md`](README.md) — documentation index.
- [`CHANGELOG.md`](../CHANGELOG.md) — canonical change history.

## Top-level layout

| Path | Responsibility |
|---|---|
| `burhan/` | Primary Python package, cognitive components, native core sources, and engine/community bridges. |
| `runtime_vendor/` | Vendored BURHAN runtime modules used by the repository's runtime packaging path; keep distinct from the primary package unless packaging ownership is explicitly reconciled. |
| `api/` | API-facing definitions and integration surfaces. |
| `apps/` | Application-level examples and agent experiences. |
| `integrations/` | External integration adapters, including the local BURHAN MCP server. |
| `examples/` | Consumer-facing example projects, including Unity examples. |
| `benchmarks/` | Benchmark harnesses, baselines, and performance experiments. |
| `eval/` | Evaluation suites and evaluation support material. |
| `tests/` | Automated tests and regression coverage. |
| `research/` | Research tracks and reproducible research material, including CIM. |
| `results/` | Retained experiment outputs and reports. |
| `docs/` | Architecture, API, integration, operations, product, and evidence documentation. |
| `release/` | Release process and release-readiness material. |
| `scripts/` | Repository automation and developer scripts. |
| `website/` | Website source and related assets. |
| `mobile_web/` | Mobile/web application material. |
| `.github/` | GitHub workflows and repository automation configuration. |
| `LICENSES/` | License-related inventory and notices. |

## Important ownership boundaries

1. **Primary package vs. vendored runtime:** `burhan/` is the primary source package. `runtime_vendor/burhan/` is a separate vendored copy/path. Identical files do not by themselves prove one copy is removable; packaging and import references must be audited first.
2. **Core vs. adapters:** native core implementation is under `burhan/core/native/`; Unity bridge material is under `burhan/bridges/unity/`; community Godot and Unreal material is under `burhan/community/`.
3. **Implementation vs. evidence:** code lives in package/integration directories; benchmark harnesses live in `benchmarks/`; retained reports and outputs live in `results/`; research-specific material lives in `research/`.
4. **Current vs. historical records:** use `docs/PROJECT_STATUS.md` for the evidence baseline and root `CHANGELOG.md` for canonical change history. Audit snapshots and backlog archives are historical unless explicitly refreshed.
5. **No implicit platform certification:** the presence of an example, adapter, package, or source directory does not establish runtime support. Use `docs/COMPATIBILITY_MATRIX.md` and `docs/PROJECT_STATUS.md`.

## Cleanup policy

- Do not remove or consolidate files solely because their contents are byte-identical.
- Before moving a path, search import statements, package manifests, CI workflows, build scripts, documentation links, and consumer examples.
- Keep compatibility paths and vendored copies until their consumers and release implications are understood.
- Do not mix research outputs with runtime source or silently overwrite historical evidence.
