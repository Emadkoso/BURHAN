# Unity and Godot Production Qualification

**Status:** Qualification plan — not a production certification.  
**Baseline:** BURHAN v2.0.0 / main at the time this document was added.

This document defines the evidence required before describing either engine integration as production-ready. A source tree, screenshot, portable unit test, or successful native compilation is useful evidence, but none alone qualifies an engine integration for production.

## Current evidence boundary

| Area | Evidence currently recorded | What it establishes | What it does not establish |
|---|---|---|---|
| Unity demo | Owner-provided Unity 2021.3.45f1 screenshot showing a 15-NPC stress-test HUD | A Unity demo was running and reported 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains in that run | Reproducibility, independent test logs, built-player behavior, target-platform coverage, or performance under a representative production workload |
| Unity integration source | Unity package, runtime bridge, existing-NPC adapter/sample, and portable C# checks are present | An integration implementation and testable interfaces exist | Unity Editor/Play Mode qualification or a supported production deployment matrix |
| Godot demo | Owner-provided Godot 4.8 screenshot and demo documentation | A Godot 4.8 demo was run | Support for all Godot 4.x versions, platforms, exported builds, or 3D NPCs |
| Godot integration source | GDExtension and GDScript bridge are present; current documented bridge targets Node2D / CharacterBody2D | A 2D integration path exists in source | Node3D / CharacterBody3D support or complete game-specific executor behavior |
| Native builds | GitHub Actions workflows build selected native targets and produce artifacts | Those exact CI build jobs can compile the native components when the corresponding run passes | Runtime loading and behavior inside every engine/editor/export target |

## Release scope must be explicit

A production claim must name the exact supported matrix. Do not use broad claims such as "Unity supported" or "Godot 4 supported" without listing tested versions, operating systems, architectures, and editor/player targets.

Initial proposed qualification matrix:

| Engine | Initial scope to qualify | Not included until separately tested |
|---|---|---|
| Unity | Unity 2021.3 LTS; Windows x86_64 Editor + Windows x86_64 player; Linux x86_64 Editor/player only if the package and host environment are explicitly tested | macOS, ARM64, Android, iOS, consoles, other Unity LTS/editor versions |
| Godot | Godot 4.8; Linux x86_64 and Windows x86_64; 2D Node2D / CharacterBody2D integration | macOS, mobile, consoles, other Godot minor versions, Node3D / CharacterBody3D |

The matrix is a proposal, not a statement that these targets have passed. Update it only with attached run evidence.

## Required Unity qualification

- [ ] Open the exact release commit in the declared Unity Editor version on a clean machine.
- [ ] Resolve the package from the documented installation method without manual source edits.
- [ ] Run all Edit Mode tests and retain the complete test result XML/log.
- [ ] Run the demo in Play Mode; retain Editor log, test output, and a short recording or equivalent artifact.
- [ ] Integrate the bridge with an existing NPC controller and prove that the host remains the sole authority for movement, physics, collision, animation, and action execution.
- [ ] Verify observation mapping and action feedback: accepted, rejected, completed, interrupted, failed, cancellation, duplicate/late feedback, and executor exceptions.
- [ ] Verify native library load on each declared Editor/player OS and architecture.
- [ ] Verify missing/incompatible native library fallback leaves the original NPC functional.
- [ ] Build and run an exported player on every declared target.
- [ ] Exercise scene unload, NPC destruction, domain reload, and application shutdown with pending decisions.
- [ ] Run a representative multi-NPC workload with disclosed hardware, scene, NPC count, tick cadence, warm-up, measurement method, frame-time percentiles, and memory use.
- [ ] Publish package contents, native binary hashes, source commit, compiler/toolchain versions, dependency inventory/SBOM, and license notices.

## Required Godot qualification

- [ ] Build the GDExtension from the exact release commit using the declared Godot/godot-cpp compatibility pair.
- [ ] Open the demo in the exact declared Godot version and retain editor/import logs.
- [ ] Run automated GDScript tests and headless project startup; retain complete logs and exit codes.
- [ ] Run the demo in the graphical editor and an exported project; retain a recording or equivalent artifact.
- [ ] Integrate with an existing Node2D / CharacterBody2D NPC controller and prove that the host remains the sole authority for movement, physics, collision, animation, and action execution.
- [ ] Verify the full decision lifecycle, cancellation, error handling, save/restore status handling, and pending-action cleanup.
- [ ] Verify native extension loading and fallback behavior on every declared OS/architecture.
- [ ] Export and run a project on each declared target.
- [ ] Measure a representative workload with disclosed hardware, scene, NPC count, tick cadence, frame-time percentiles, and memory use.
- [ ] Publish extension binary hashes, source commit, compiler/toolchain versions, godot-cpp revision, dependency inventory/SBOM, and license notices.
- [ ] If 3D support is claimed, implement and independently qualify a Node3D / CharacterBody3D bridge and sample; 2D tests do not satisfy this requirement.

## Cross-engine acceptance gates

Both integrations must satisfy all of the following before production-ready wording is approved:

1. **Reproducible install:** a new developer follows the published steps on a clean environment without undocumented manual fixes.
2. **Correct host boundary:** BURHAN proposes decisions; the game validates and executes them. No hidden second movement authority.
3. **Lifecycle correctness:** each accepted action receives exactly one truthful terminal outcome; stale, duplicate, cancelled, and failed actions are handled safely.
4. **Failure isolation:** missing libraries, malformed observations, exceptions, and shutdown do not corrupt or disable the host NPC controller.
5. **Persistence contract:** any advertised save/restore behavior survives process restart and rejects malformed or incompatible state; otherwise document it as in-memory only.
6. **Performance evidence:** workload, hardware, configuration, sample count, and latency/memory measurements are published. A single screenshot timing is not a performance guarantee.
7. **Release integrity:** artifacts are tied to an immutable source commit, checksummed, built in CI, and accompanied by dependency and license information.
8. **Support policy:** supported versions/platforms, known limitations, and a reproducible bug-report path are published.

## Release decision

- **Demo proven:** a recorded demonstration exists.
- **Integration implemented:** source and interfaces exist.
- **CI build/test passed:** named automated jobs passed on a specific commit.
- **Engine-qualified:** the exact editor and exported-player matrix above has passed with retained artifacts.
- **Production-ready:** all required gates for the explicitly declared scope are closed, release artifacts are reproducible, and support/ownership obligations are in place.

Do not collapse these states into one label. A failure or missing artifact blocks only the affected target; it must not be silently treated as a pass.
