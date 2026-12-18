# BURHAN Release and Distribution Checklist

A checked item must have reproducible evidence tied to the exact commit and artifact being released. A source file, screenshot, portable build, or successful CI workflow is not by itself engine runtime validation or commercial rights clearance.

## Current baseline

- Current public release: [BURHAN v2.0.0](https://github.com/Emadkoso/BURHAN/releases/tag/v2.0.0).
- Current product identity: BURHAN (formerly SENTIENCE); legacy package names and source paths may remain.
- The adopted direction is **open source + paid services**. This checklist does not authorize an exclusive license or proprietary sale of MIT-covered code.
- Root MIT and Python package metadata do not establish uniform licensing for every repository component. The Unity package carries a separate proprietary notice; see [Rights Audit](../docs/RIGHTS_AUDIT.md).
- The rights audit and commercial technical audit remain incomplete. No commercial deliverable is cleared for customer transfer.

## 1. Source and release identity

- [ ] Release tag points to the intended immutable source commit.
- [ ] Release notes match the actual code, package metadata, and compatibility matrix.
- [ ] Root README, docs index, project status, changelog, and compatibility matrix use the BURHAN identity consistently.
- [ ] Legacy `sentience` package paths/names are documented as compatibility identifiers rather than presented as a second current product.
- [ ] All generated artifacts identify the exact source commit.

## 2. Automated validation

- [ ] Required CI workflows pass on the exact release commit.
- [ ] Skipped jobs are documented and are not counted as passes.
- [ ] Python package build and isolated install checks pass.
- [ ] Native C/C++ consumer and lifecycle tests pass for each declared build target.
- [ ] Portable C# tests pass; their scope is not described as Unity Editor/Play Mode validation.
- [ ] Live provider tests, when intentionally run, retain provider/model, usage, budget, trial denominator, and sanitized failure data.

## 3. Unity qualification

- [ ] Clean project opens in the declared Unity Editor version.
- [ ] Package resolves through the documented install path without undocumented edits.
- [ ] Edit Mode and Play Mode suites pass with complete logs.
- [ ] Existing-NPC adapter preserves the game's original controller as the sole action executor.
- [ ] Decision lifecycle, cancellation, duplicate/late feedback, exceptions, scene unload, and destruction are tested.
- [ ] Native plugin loads and fallback behaves safely on each declared OS/architecture.
- [ ] Exported player builds and runs on each declared target.
- [ ] Performance and memory measurements include hardware, workload, NPC count, tick cadence, warm-up, sample count, and percentiles.

Owner-provided Unity 2021.3.45f1 screenshot evidence reports a 15-NPC scenario with 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick. This is one demo run; it does not close the checklist above.

## 4. Godot qualification

- [ ] Clean project imports in the declared Godot version.
- [ ] GDExtension builds against the recorded godot-cpp revision.
- [ ] Headless and graphical startup pass with retained logs.
- [ ] Existing-NPC observation and executor Nodes preserve the host controller as the sole action executor.
- [ ] Decision lifecycle, cancellation, duplicate/late feedback, and shutdown are tested.
- [ ] Extension loading and fallback pass on each declared OS/architecture.
- [ ] Exported project builds and runs on each declared target.
- [ ] Performance and memory measurements are reproducible and documented.
- [ ] 3D support is claimed only after a separate Node3D/CharacterBody3D implementation and qualification.

Owner-provided Godot 4 screenshot evidence shows a running three-NPC demo. It does not establish every Godot 4 minor version, platform, exported build, or 3D support.

## 5. Distribution integrity and rights

- [ ] Native binaries are tied to source commits and reproducible build records.
- [ ] Binary hashes and build IDs are recorded.
- [ ] Dependency inventories/SBOMs cover Python, native, Unity, Godot, and shipped artifacts.
- [ ] Third-party notices and licenses are preserved.
- [ ] Historical file-level licenses and prior distributions are reviewed.
- [ ] Exact customer deliverable is inspected and its license basis documented.
- [ ] Qualified legal review closes ownership, license, and contract questions before any paid transfer.

## 6. Release decision

Do not use "production ready" as a repository-wide label unless the exact supported scope is named and all relevant technical, distribution, support, and rights gates are closed. A successful demo or CI run is not a substitute for those gates.
