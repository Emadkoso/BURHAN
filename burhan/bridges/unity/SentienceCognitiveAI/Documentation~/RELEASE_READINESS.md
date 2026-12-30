# BURHAN NPC Brain Unity 2.0.0 — Release readiness

**Package:** `com.entity8.sentience-cognitive-ai`  
**Package version:** `2.0.0`  
**Unity baseline:** `2021.3`  
**Merged PR:** [#368](https://github.com/Emadkoso/BURHAN/pull/368)  
**Merge commit:** `d27a814c5559dcb290db3f3d5d02ad498d5e41da`  
**Documentation status:** this document records the state after PR #368 was merged to `main`. It does not announce a separate GitHub Release, immutable package tag, customer archive, or completed commercial launch.

## 1. Package facts

- UPM package path: `burhan/bridges/unity/SentienceCognitiveAI`.
- Package ID/version: `com.entity8.sentience-cognitive-ai` / `2.0.0`.
- Unity baseline declared by the manifest: `2021.3`.
- Declared Unity modules: `com.unity.modules.tilemap` and `com.unity.modules.ai`.
- The managed C# `NPCBrain` path is separate from the native bridge and does not require the native plugin.
- The host game remains responsible for authoritative perception, action validation, execution, and reporting actual outcomes.

## 2. Merge and legal-document state

PR #368 is merged into `main` at `d27a814c5559dcb290db3f3d5d02ad498d5e41da`.

The package-level `LICENSE` and `NOTICE` were updated in that merged change. Their inventory references now point to the adjacent package-root `THIRD_PARTY.txt`, and their platform description identifies the Linux x86_64 native library without claiming Windows or macOS native binaries. Those files are not modified by this documentation-only follow-up.

The license text describes intended additional commercial terms and states that prior open-source grants are not withdrawn. Its commercial grant uses the wording “intends to grant”; this document does not convert that wording into a definitive legal conclusion or represent that a legal review has occurred. Formal legal review and approval of customer-facing terms remain outstanding.

See [the component inventory](../THIRD_PARTY.txt) for the bounded package file/dependency inventory. It is a technical inventory, not a legal opinion or independent chain-of-title proof.

## 3. Platform and integration matrix

| Integration path | Current evidence | Status |
|---|---|---|
| Managed NPCBrain — Unity Editor | Owner confirms successful clean Unity 2021.3 import/compile and manual scene behavior: NPCs moved, avoided the wall, and reached the goal; owner also confirmed all six NPCs reached their objectives. | Owner-confirmed manual qualification. Not an independent Unity Editor CI run. |
| Managed NPCBrain — Windows x86_64 Player | Owner confirms the Player build completed. | Build confirmed by owner; Player launch/runtime acceptance is not established by that build alone. |
| Managed NPCBrain — Linux x86_64 Player | Owner confirms the Player build completed. | Build confirmed by owner; Player launch/runtime acceptance is not established by that build alone. |
| Native bridge — Linux x86_64 | Package contains `Plugins/x86_64/libsentience_core.so`; native library load and C ABI consumer checks have passed in CI. | Native binary/ABI CI checks are evidenced. Unity Linux Editor P/Invoke and Linux Player runtime qualification are not established. |
| Native bridge — Windows x86_64 | No Windows native DLL/importer artifact is included. | Not supported by this package release. |
| Native bridge — macOS | No macOS native library/importer artifact is included. | Not supported by this package release. |

Do not describe the Linux native bridge as Unity-runtime-qualified: a Linux CI shared-library/C ABI test is not a Unity Editor P/Invoke test and is not a Unity Player runtime test. Do not claim native Windows or macOS support.

## 4. CI evidence versus owner-confirmed Unity evidence

### Post-merge CI

GitHub Actions push run [52713854099](https://github.com/Emadkoso/BURHAN/actions/runs/52713854099), associated with the merged revision, completed successfully. The retrieved job list shows successful selected BURHAN suites, including NPC native C++17/C ABI, NPC ctypes/lifecycle, C# semantic memory/Unity bridge regression, Unity package provenance, and the Product CI gate.

This run does not show a Unity Editor launch, a clean Unity UPM consumer-project import/build, or Unity Player runtime testing. It must not be used as evidence for those activities.

### Earlier PR-associated package qualification

The PR-associated Unity Package Audit and BURHAN MCP acceptance workflows were reported successful before merge. The package audit covered static package checks and native Linux binary/C ABI checks. These results are distinct from post-merge CI and do not qualify the native bridge inside Unity Linux Editor or Player.

### Owner-confirmed manual checks

The project owner confirms:
- clean Unity 2021.3 consumer-project package import/compile without visible Console errors;
- Windows x86_64 and Linux x86_64 Player builds completed;
- manual NPC movement, obstacle avoidance, and goal arrival in Unity;
- all six NPCs reached their objectives.

These are owner-confirmed manual/build results, not independently reproduced Unity CI results. Player build completion does not establish Player launch/runtime acceptance.

## 5. Remaining qualification and release work

### Native Linux bridge
- [ ] Run the package in Unity 2021.3 Editor on Linux x86_64 and verify the native plugin loads through Unity P/Invoke.
- [ ] Exercise the Existing NPC + NavMesh bridge end-to-end: observation, native decision, host action execution, and terminal feedback.
- [ ] Build and launch a Linux x86_64 Player using the native bridge and retain logs proving load, decisions, execution, and terminal feedback.

### Managed package and distribution
- [ ] Capture Windows and Linux Player launch/runtime acceptance if those runtime claims are needed.
- [ ] Confirm and document the Unity AI Navigation prerequisite/version for the ExistingNpcNavMesh sample; it is not pinned as a package dependency in `package.json`.
- [ ] Create and verify an immutable package version reference (tag or commit-based distribution instructions) before recommending a reproducible production dependency.
- [ ] Build a package-only customer archive and checksum only after its contents and notices are approved.

### Legal and commercial operations
- [ ] Obtain qualified review and approval of the commercial grant and customer-facing terms, including the “intends to grant” wording.
- [ ] Confirm the treatment of all prior open-source grants and third-party components.
- [ ] Approve customer archive notices and terms.
- [ ] Define commercial operations before offering paid sales: pricing, payment/tax handling, purchaser records, support contact/SLA, refund terms, and applicable jurisdiction.

## 6. Release decision

**Repository integration:** complete. PR #368 is merged into `main`; package metadata is version 2.0.0.

**Technical evidence:** the retrieved post-merge CI jobs passed for the listed suites. Earlier PR-associated package audit results provide additional static/native Linux checks. Neither set establishes Unity Linux native runtime or Player runtime.

**Managed Unity evidence:** clean import/compile, Windows/Linux Player builds, and manual NPC behavior are owner-confirmed. Player launch/runtime acceptance remains unverified.

**Native platform scope:** Linux x86_64 artifact only. Unity Linux native runtime remains unqualified; Windows/macOS native bridge support is not included.

**Publication/commercial status:** no dedicated GitHub Release, immutable package tag, verified customer archive, pricing, support SLA, or complete commercial operations are established by this documentation update. Do not announce a completed commercial launch on this evidence alone.
