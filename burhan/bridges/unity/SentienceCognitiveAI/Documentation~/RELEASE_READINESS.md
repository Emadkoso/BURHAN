# Commercial release readiness

**Audited main/base commit:** `966787b5e2361ff6f33d5a09b39f68701065447d`  
**Package:** `com.entity8.sentience-cognitive-ai`  
**Package metadata version:** `2.0.0`  
**Audit branch:** `audit/npc-brain-commercial-readiness`  
**Decision:** technical preparation is progressing; a paid standalone SDK release is **not cleared**.

## 1. Verified package facts

- The UPM package is at `burhan/bridges/unity/SentienceCognitiveAI`.
- `package.json` declares package ID `com.entity8.sentience-cognitive-ai`, version `2.0.0`, Unity baseline `2021.3`, and Unity built-in module dependencies `com.unity.modules.tilemap` and `com.unity.modules.ai`.
- The package contains Runtime, Editor, Plugins, Samples, package LICENSE, NOTICE, and Unity metadata.
- The managed API includes `NPCBrain.Step(WorldObservation)`; the Unity-facing components include `SentienceAgent`, `SentienceConfig`, and `SentienceExistingNpcBridge`.
- The native existing-NPC sample requires a host observation source, host action executor, baked NavMesh, and compatible native library.
- The six-NPC independent-objective acceptance project is separate from the installable package.

## 2. File and rights inventory

See [THIRD_PARTY.txt](../THIRD_PARTY.txt). It lists every non-metadata C# source file in the package by component area, the native source/build inputs, the packaged binary, Unity-generated metadata, and external Unity dependencies.

The inventory deliberately distinguishes:
- repository/header attribution evidence;
- the license terms asserted by the repository;
- third-party dependencies that are referenced but not vendored;
- ownership or license-chain questions that remain unresolved.

**No file is certified as exclusively owned solely because it appears in the repository.** The root MIT license says it applies only to project-owned material. Some managed C# files carry proprietary-use headers. The package commercial license also says it preserves prior open-source grants. These are overlapping signals that require file-level provenance and legal review, not an automated license rewrite.

### Broken license-inventory path

The package root contains a regular file named `LICENSE`. Both that file and `NOTICE` refer to `LICENSE/THIRD_PARTY.txt`. A regular file named `LICENSE` and a directory named `LICENSE` cannot coexist at the same path. The provisional technical inventory is therefore at package-root `THIRD_PARTY.txt`.

This PR does **not** modify the license text or NOTICE because correcting legal-document references requires owner/legal approval. The stale reference remains a release blocker until approved wording is supplied.

### Rights questions requiring owner/legal decision

1. Confirm authorship, assignment, and rights chain for every Unity-managed C# file, Editor script, and sample.
2. Reconcile the root MIT license, proprietary source headers, package commercial customer license, public source visibility, and historical grants.
3. Confirm whether all native core source and the packaged Linux binary are project-authored and whether the binary was built from the current source revision.
4. Identify any incorporated third-party code in native sources and provide exact upstream notices/license texts.
5. Approve corrected references to the component inventory without silently changing commercial terms.

## 3. Native platform matrix

| Integration path / target | Repository evidence | Current distribution conclusion |
|---|---|---|
| Managed C# NPCBrain | C# runtime source is present; this path does not P/Invoke the native plugin | Source/package path exists. Unity clean-import and player-target qualification still required; do not claim tested support across all platforms. |
| Native bridge — Linux x86_64 | `Plugins/x86_64/libsentience_core.so`; importer enables Editor Linux x86_64 and Standalone Linux64 x86_64 | Artifact is packaged and metadata is aligned. Load/ABI smoke test is added to CI; this does not replace Unity Editor/player qualification. |
| Native bridge — Windows x86_64 | Package LICENSE names `Plugins/Windows/x86_64/sentience_core.dll`, but no DLL or Windows importer metadata exists in the package tree | Not distributable from the current package tree. Source build configuration is not a shipped binary. |
| Native bridge — macOS | No `.dylib` or macOS plugin importer entry exists in the package tree | Not distributable from the current package tree. |
| Unity Editor / player versions beyond declared baseline | Metadata declares Unity 2021.3 only | No broader compatibility claim established. |

The native source has CMake configuration describing Linux, Windows, and macOS build outputs. That is build intent, not evidence that corresponding native artifacts are present, imported correctly, or tested in Unity.

## 4. Distribution routes

### Unity Package Manager Git URL

The package subdirectory can be referenced as:

```text
https://github.com/Emadkoso/BURHAN.git?path=/burhan/bridges/unity/SentienceCognitiveAI#main
```

This is a mutable branch reference, not a reproducible production pin. A release candidate should use an owner-approved immutable tag/commit and a clean Unity consumer project.

### GitHub Release archive

A repository-wide archive contains more than the Unity package. A package-only archive must be assembled and inspected, include only intended package files, preserve required notices, and carry a SHA-256 checksum. No such artifact is created by this audit.

## 5. Automated technical checks added

The audit branch adds:
- `tools/ci/validate_unity_upm_package.py`: validates package manifest identity/version/baseline, required package entries, declared built-in modules, Linux ELF64 x86_64 architecture, Unity PluginImporter platform settings, missing platform binaries, and the stale inventory reference. It can load the committed Linux binary and check the exported adapter ABI major version.
- `.github/workflows/unity-package-audit.yml`: runs the static package checks and Linux native load check, builds the native source with CMake, and runs the native C ABI consumer test.

The workflow is a Linux CI check. It does not launch Unity Editor, resolve the package in a fresh Unity project, bake NavMesh, or build a Unity player.

### Clean Unity project qualification still required

For the managed path:
1. Install from the exact candidate tag/commit in a clean Unity 2021.3 project.
2. Verify Package Manager resolution and compilation.
3. Run managed NPCBrain tests and the six-NPC acceptance scene.
4. Build and run a player on each platform that will be advertised.

For the native bridge:
1. Repeat the clean install.
2. Verify the native plugin loads in the Editor.
3. Run the existing-NPC NavMesh sample and check decision feedback lifecycle.
4. Build and run the player on Linux x86_64.
5. Do not advertise Windows/macOS native bridge until binaries, importer metadata, and runtime tests exist.

Unity Editor results must remain distinct from GitHub Actions, CMake, and portable native tests.

## 6. Remaining release blockers

- Owner/legal confirmation of file-level ownership and historical license grants.
- Corrected legal-document reference path, approved by the owner/legal reviewer.
- Verified third-party notices and native binary provenance.
- Decide whether the first native bridge release is explicitly Linux x86_64 only.
- Clean Unity consumer-project install and Editor/player qualification.
- Package-specific immutable release tag, package-only archive, and SHA-256 checksum.
- Commercial operations (price, payment, purchaser records, support channel, SLA, refund policy) only if the owner chooses to sell the SDK.

## Release decision

**UPM package structure:** present; static validation is being automated.  
**Managed NPCBrain:** technically present; clean Unity consumer install/player qualification remains outstanding.  
**Native bridge:** Linux x86_64 artifact present; other native targets are not currently packaged.  
**Legal/commercial clearance:** not established.  
**Public release, pricing, license changes, and GitHub Release publication:** not performed or authorized.
