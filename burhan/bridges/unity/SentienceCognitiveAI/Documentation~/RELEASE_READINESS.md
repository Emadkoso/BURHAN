# Commercial release readiness

**Audited main/base commit:** `966787b5e2361ff6f33d5a09b39f68701065447d`  
**Audit head before this revision:** `75ddfb5842f0e52fcce3ab3c5f9fb56a620f4b80`  
**Package:** `com.entity8.sentience-cognitive-ai`  
**Package metadata version:** `2.0.0`  
**Initial product target:** managed NPCBrain on Windows x86_64 and Linux x86_64; native bridge initially Linux x86_64 only.  
**Decision:** managed NPCBrain clean-project import and Windows/Linux player builds are owner-confirmed complete for this qualification pass. Native bridge Unity/Linux runtime qualification and legal-document clearance remain outstanding. Owner-confirmed results are distinguished from CI-verified results below.

## 1. Verified package facts

- UPM package path: `burhan/bridges/unity/SentienceCognitiveAI`.
- `package.json`: package ID `com.entity8.sentience-cognitive-ai`, version `2.0.0`, Unity baseline `2021.3`.
- Declared built-in modules: `com.unity.modules.tilemap` and `com.unity.modules.ai`.
- Managed API includes `NPCBrain.Step(WorldObservation)`; Unity-facing components include `SentienceAgent`, `SentienceConfig`, and `SentienceExistingNpcBridge`.
- The managed NPCBrain implementation is distinct from the optional native bridge. The managed code path does not require the native plugin; the native-facing integration does.
- The six-NPC independent-objective acceptance project is separate from the installable package.

## 2. Component inventory and rights

See [THIRD_PARTY.txt](../THIRD_PARTY.txt). It reconciles the package tree at the audited commit: 69 tracked files (35 non-.meta files and 34 .meta files), including C# runtime/editor/sample files, documentation, assembly definitions, package manifest, legal documents, native source inputs, and the packaged Linux binary.

The owner has expressly confirmed ownership of the project-authored BURHAN/NPC Brain materials. The inventory records that as owner attestation. It does not extend to Unity software/APIs or third-party components and does not withdraw prior open-source grants.

The existing root MIT license and package license assert that the native core is MIT-licensed. That existing assertion must be honored unless a qualified legal review establishes a different file-level position; it must not be re-described as exclusive proprietary ownership. The package's commercial customer license also preserves prior grants.

### Unresolved legal-document defect

The package LICENSE and NOTICE refer to `LICENSE/THIRD_PARTY.txt`. The package root already contains a regular file named `LICENSE`, so the nested path cannot exist. The technical inventory is at package-root `THIRD_PARTY.txt`. Neither LICENSE nor NOTICE was changed. A separately approved legal edit is required before customer delivery.

The package LICENSE also names a Windows DLL that is absent from the current package tree. No Windows native bridge support may be claimed on the basis of that text or the CMake build configuration alone.

## 3. Platform matrix

| Path / target | Current evidence | Release conclusion |
|---|---|---|
| Managed NPCBrain — Windows x86_64 | Owner confirms clean Unity 2021.3 project import/compile without visible errors and Windows player build completed. Earlier Unity Editor Tilemap test visibly avoided the wall and reached the goal. | Managed Editor path demonstrated; clean-project import and player build are owner-confirmed, not independently reproduced by CI. Windows player runtime acceptance remains separately unverified. |
| Managed NPCBrain — Linux x86_64 | Owner confirms Linux player build completed without visible errors. Managed implementation has no native plugin dependency. | Build is owner-confirmed; Linux player runtime acceptance remains separately unverified. |
| Native bridge — Linux x86_64 | Packaged `Plugins/x86_64/libsentience_core.so`, ELF64 x86_64, importer enables Linux Editor and Standalone Linux64 x86_64. Current-head CI loads the packaged binary and runs the C ABI consumer. | Native binary/ABI checks pass in CI. Unity Linux Editor plugin load, `SentienceExistingNpcBridge` decision/feedback loop, and Linux player runtime remain pending. |
| Native bridge — Windows x86_64 | No `.dll` or Windows PluginImporter metadata in package tree | Not included in first release; do not claim native Windows support. |
| Native bridge — macOS | No `.dylib` or macOS PluginImporter metadata | Unsupported/not included. |
| Unity versions | Package declares Unity 2021.3 | No compatibility claim for other Unity versions. |

The first Windows/Linux product scope is therefore the managed NPCBrain path on both platforms, plus the native bridge on Linux x86_64 only. The absence of a Windows native DLL does not by itself block the managed path, but it blocks the Windows native bridge.

## 4. CI evidence and separate native checks

The Unity Package Audit workflow runs:
1. Static UPM manifest/layout and Linux ELF/PluginImporter checks.
2. Dynamic load of the committed package `.so` and ABI version query.
3. Compilation and execution of the existing C ABI consumer test against the packaged `.so` and current `sentience_c_api.h`.
4. A separate CMake build from native source.
5. A separate C ABI consumer test against the freshly built source library.

The packaged-binary test and source-build test are intentionally separate. A source build passing does not prove the shipped binary matches the current ABI. The packaged-binary consumer test exercises the declared adapter lifecycle/feedback/persistence and legacy C API against the actual file shipped in the package.

This workflow does not launch Unity Editor, resolve UPM dependencies in a clean Unity project, bake NavMesh, or build Windows/Linux Unity players.

## 5. Unity clean-install qualification

### What CI can verify without Unity Editor
- JSON validity and required UPM manifest fields.
- Package directory/file presence and assembly definition references at a static level.
- Presence and architecture of the Linux native binary.
- PluginImporter text settings for Linux x86_64.
- Native dynamic load, ABI version, and C ABI consumer behavior.
- Native source compilation and source-linked C ABI tests.

### What requires Unity Editor / an actual Unity installation
For both managed Windows and Linux targets:
1. Create a clean Unity 2021.3 consumer project.
2. Add the exact candidate package Git URL/commit through Package Manager.
3. Confirm package resolution, script compilation, and absence of Console errors.
4. Run managed EditMode/PlayMode tests and the six-NPC independent-objective acceptance scene.
5. Build and run Windows x86_64 and Linux x86_64 players separately.

For the Linux native bridge:
1. In Unity Editor on Linux, confirm the plugin is imported and loaded.
2. Run the Existing NPC + NavMesh sample with a baked NavMesh and observe decision/feedback lifecycle.
3. Build and run a Linux x86_64 player.

A Windows Editor test of the managed path does not qualify Linux, and a Linux native smoke test does not qualify Windows. Capture Editor version, OS, package commit, build target, Test Runner XML, Console log, and player log.

## 6. Separate final acceptance checklists

### A. Managed NPCBrain package
- [x] Package manifest, runtime/editor assembly definitions, source files, samples, and docs are present in the audited tree.
- [x] Managed API is separated from native P/Invoke code.
- [x] Owner-confirmed clean Unity 2021.3 project import/compile with no visible Console errors.
- [x] Owner-confirmed Windows x86_64 player build.
- [x] Owner-confirmed Linux x86_64 player build.
- [x] Owner confirms the earlier Missing Script/Unknown Behaviour warning is no longer present.
- [ ] Independent CI reproduction of Unity Editor import/builds (requires Unity-capable licensed runners).
- [ ] Windows and Linux player runtime acceptance logs, distinct from build completion.
- [ ] Managed tests and six-NPC independent-objective acceptance in Unity Editor.
- [ ] Confirm the sample's Unity AI Navigation dependency/version and installation instructions.
- [ ] Final immutable package pin and package-only archive/checksum after approvals.

### B. Native bridge package
- [x] Linux x86_64 shared library is packaged and importer metadata selects Linux Editor/Linux64 x86_64.
- [x] Packaged library dynamically loads in Linux CI and reports adapter ABI 1.0.
- [x] Current C ABI consumer test passes against the packaged Linux library.
- [x] Native source builds separately and its C ABI consumer test passes separately.
- [ ] Unity Linux Editor plugin-load qualification.
- [ ] ExistingNpcNavMesh bridge observation → native decision → action execution → terminal feedback acceptance in Unity Linux Editor.
- [ ] Linux player runtime acceptance of ExistingNpcNavMesh bridge.
- [ ] Windows native DLL and importer metadata — not part of first release; only reconsider in a later, separately tested change.
- [ ] macOS binary/importer — out of scope.

## 7. Owner/legal/commercial decisions still required

1. Approve the exact commercial grant for managed C# package files and samples, while preserving any prior open-source grants.
2. Confirm the native core/binary remain MIT as stated in existing documents; if so, retain MIT notices and do not represent those files as exclusive proprietary IP.
3. Approve a future correction to the impossible `LICENSE/THIRD_PARTY.txt` references. This audit intentionally leaves LICENSE and NOTICE unchanged.
4. Decide whether Unity AI Navigation becomes a declared package dependency or remains a separately installed sample prerequisite.
5. Approve the final notices and customer archive composition, including the mismatch between the LICENSE's Windows DLL statement and the absent artifact.
6. Choose commercial operations before selling: price, payment/tax handling, purchaser records, support contact/SLA, refund terms, and applicable jurisdiction. No pricing or sale workflow is created here.

## Release decision

**Technical CI:** all three PR-associated workflows passed; packaged Linux native binary and source-build checks are separately successful.  
**Managed Windows/Linux:** architecture is suitable for the intended first-release scope, but actual Unity clean-install/player qualification remains pending.  
**Native bridge:** technically evidenced in Linux CI only; Linux Unity/player qualification pending; Windows/macOS native bridge not included.  
**Legal:** owner attestation recorded, but prior grants, MIT boundary, stale legal reference, and notice/archive details still need formal resolution.  
**Commercial:** sale is an owner-approved goal, but price/terms/payment/support operations are not set.  
**PR status:** retain Draft; do not merge, tag, publish, or create a customer archive as part of this audit.
