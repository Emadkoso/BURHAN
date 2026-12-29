# BURHAN NPC Brain for Unity — Release notes draft

**Package metadata version:** 2.0.0  
**Unity baseline declared in package metadata:** 2021.3  
**Release status:** documentation draft only; no dedicated Unity package release is being published by this change.

## Included package surface

- Managed C# `NPCBrain` decision API with belief, homeostasis, navigation, prediction, self-model, and anti-stuck components.
- Unity Tilemap demonstration component and ScriptableObject configuration.
- Existing-NPC native bridge with explicit observation and action-execution contracts.
- Existing-NPC NavMesh sample.
- Native interop source, editor tooling, and package metadata.

## Integration boundary

The package produces structured decisions. The host game remains responsible for authoritative perception, action validation, movement, physics, animation, interactions, and reporting actual execution outcomes.

The managed NPCBrain and native existing-NPC bridge are separate paths. The native bridge requires a compatible native library; it does not silently substitute the managed path when that library is unavailable.

## Qualification evidence

The repository contains Unity qualification projects and CI checks. The six-NPC independent-key/goal acceptance scenario was merged in PR #365 and its Unity run was confirmed by the project owner. This note does not claim that every supported Editor/player platform combination has been independently built and tested.

## Known release blockers

- The package-level commercial license references `LICENSE/THIRD_PARTY.txt`, but that inventory file was not present at the audited package path.
- The package license names a Windows native DLL that was not present in the package's Plugins directory listing. The audited package tree listed a Linux x86_64 shared library only.
- No package-specific immutable release tag or verified distributable artifact was established by this documentation change.
- The repository is public and contains historical source and prior license grants. The effect of any additional commercial license must be reviewed; this documentation does not claim that existing grants can be withdrawn.
- No paid support SLA, warranty, pricing, or third-party security certification is announced.

Do not use these draft notes as a public commercial launch announcement until the blockers in [Release readiness](RELEASE_READINESS.md) have been resolved and the owner approves publication.