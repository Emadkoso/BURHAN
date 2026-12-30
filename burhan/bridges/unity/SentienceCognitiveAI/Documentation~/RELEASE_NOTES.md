# BURHAN NPC Brain for Unity 2.0.0 — Release notes

**Package:** `com.entity8.sentience-cognitive-ai`  
**Package metadata version:** `2.0.0`  
**Unity baseline:** `2021.3`  
**Repository integration:** merged by [PR #368](https://github.com/Emadkoso/BURHAN/pull/368) into `main` at `d27a814c5559dcb290db3f3d5d02ad498d5e41da`.

These notes describe the package state in the repository. They are not a GitHub Release announcement and do not represent that a dedicated immutable package tag, customer archive, or commercial sales workflow has been published.

## Included package surface

- Managed C# `NPCBrain` decision API and supporting belief, homeostasis, navigation, prediction, self-model, and anti-stuck components.
- Unity Tilemap demonstration component and configuration.
- Existing-NPC native bridge with explicit observation and action-execution contracts.
- Existing-NPC NavMesh sample.
- Native interop source, editor tooling, and UPM package metadata.

## Integration boundary

The package produces structured decisions. The host game remains responsible for authoritative perception, action validation, movement, physics, animation, interactions, and reporting actual execution outcomes.

The managed NPCBrain path and native existing-NPC bridge are separate integration paths. The managed path does not require the native plugin. The native bridge requires its platform-compatible native library and does not silently substitute managed-brain movement when that library is unavailable.

## Platform scope

- Managed NPCBrain: Windows x86_64 and Linux x86_64 build completion is owner-confirmed.
- Native bridge: the package includes a Linux x86_64 `libsentience_core.so` only.
- Native bridge on Windows and macOS is not included and must not be advertised as supported.

The owner confirms successful clean Unity 2021.3 package import/compile and manual Unity scene behavior, including obstacle avoidance and goal arrival; the owner also confirms all six NPCs reached their objectives. The owner confirms Windows and Linux Player builds completed. These are owner-confirmed results, not independent Unity CI runs. Player build completion does not establish Player launch/runtime acceptance.

CI has separately exercised native Linux library/C ABI checks and package provenance. CI results do not establish Unity Linux Editor P/Invoke loading or Linux Player runtime operation of the native bridge; those remain unqualified.

## Legal and commercial status

The package-level `LICENSE` and `NOTICE` were corrected in the merged PR #368 to reference the adjacent `THIRD_PARTY.txt` inventory and to describe the actual Linux-only native artifact scope. The commercial grant and customer-facing terms still require qualified legal review and approval. No legal certification or jurisdiction-specific enforceability is represented.

No pricing, payment/tax workflow, support SLA, verified customer archive, or dedicated GitHub Release/tag is announced by these notes.

See [Release readiness](RELEASE_READINESS.md) for the evidence matrix and outstanding work. Do not treat these notes as an announcement that the commercial launch is complete.
