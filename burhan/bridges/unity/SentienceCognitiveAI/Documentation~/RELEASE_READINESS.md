# Commercial release readiness

**Audited base commit:** `966787b5e2361ff6f33d5a09b39f68701065447d`  
**Package:** `com.entity8.sentience-cognitive-ai`  
**Package metadata version:** `2.0.0`  
**Assessment:** package structure and documentation can be prepared; a paid standalone SDK release is **not cleared** by this audit.

## Verified package facts

- A Unity Package Manager package exists at `burhan/bridges/unity/SentienceCognitiveAI`.
- `package.json` declares version `2.0.0`, Unity `2021.3`, and package ID `com.entity8.sentience-cognitive-ai`.
- The package contains Runtime, Editor, Plugins, Samples, a package-level `LICENSE`, and `NOTICE`.
- The managed API includes `NPCBrain.Step(WorldObservation)`; the Unity-facing components include `SentienceAgent`, `SentienceConfig`, and `SentienceExistingNpcBridge`.
- The native existing-NPC sample requires a host observation source, a host action executor, a baked NavMesh, and a compatible native library.
- The six-NPC independent-objective acceptance project is separate from the installable package and should remain a qualification/example project, not be represented as package runtime code.

## Distribution options

### Git URL / Unity Package Manager

The package subdirectory can be referenced through a Git URL:

```text
https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main
```

This is a mutable branch reference. It is useful for evaluation but not a reproducible release pin. A production release should use a dedicated immutable tag or commit and a verified package installation test from a clean Unity project.

### GitHub Release archive

A GitHub Release can distribute a tagged source archive, but a repository-wide archive includes much more than this Unity package. Before using it commercially, prepare and verify a package-only archive containing the intended package directory, required native artifacts, notices, and documentation. Do not imply that a package-only binary or source artifact has been built by this documentation PR.

## Release blockers — must be resolved before paid publication

### 1. Rights and license provenance

- The repository root has an MIT license applying to project-owned material.
- The package directory has a separate commercial customer license and NOTICE. The package license itself states that it does not revoke or narrow prior open-source grants.
- Runtime C# files contain proprietary-use headers, while the public repository and its history expose the source. The actual file-by-file grant history and ownership must be reconciled.
- Both the package license and NOTICE refer to `LICENSE/THIRD_PARTY.txt`; that file was not found at the referenced package path.
- The package license names a Windows native DLL as included, but that DLL was not present in the audited package Plugins directory listing.

**Required action:** complete a file-level rights/provenance inventory, restore or correct all referenced notices, identify all prior grants and binary origins, and obtain qualified legal review. Do not assume that a new commercial license can retroactively withdraw earlier permissions.

### 2. Native platform completeness

The audited package Plugins directory listed `Plugins/x86_64/libsentience_core.so`. It did not list the Windows DLL named by the license or a macOS native library.

**Required action:** either supply, license, and test each advertised platform artifact with correct Unity PluginImporter settings, or explicitly scope the commercial package to the platforms that are actually packaged and tested. Do not claim Windows/macOS native-bridge support based only on source code or CI compilation.

The managed C# NPCBrain path is distinct and does not use this native library; do not conflate its availability with native bridge platform support.

### 3. Reproducible release artifact

No package-specific immutable release tag or package-only artifact was established in this audit.

**Required action:** choose an approved version, create a dedicated tag only after owner approval, build a package-only archive, record SHA-256 checksums, and test installation from that exact tag in a clean Unity project.

### 4. Clean-project qualification

The repository has Unity qualification projects and source-level/CI checks, but this audit did not run a fresh consumer-project install, compile, native plugin load, or exported-player build for each target.

**Required action:** retain clean-install evidence for the managed path and each platform-specific native path that will be advertised. Keep Unity Editor results distinct from CI and portable .NET results.

### 5. Commercial operations

No pricing, payment flow, purchaser entitlement process, support SLA, refund policy, or commercial support channel was verified.

**Required action:** define these only if the owner chooses to sell the SDK. They are not assumed by this documentation work.

## Not blockers for documentation-only preparation

- The package has a valid UPM `package.json` and a declared Unity baseline.
- The package contains a sample folder and core source documentation can be added without changing runtime behavior.
- The six-NPC acceptance project already provides a separate qualification scenario.

## Release decision

**Documentation preparation: suitable to review.**  
**Public paid standalone SDK release: blocked pending the items above.**  
**Public release publication, pricing, and license changes: not performed or authorized by this PR.**