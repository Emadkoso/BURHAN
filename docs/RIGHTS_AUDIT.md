# BURHAN Rights and Distribution Audit

BURHAN was previously named SENTIENCE. Historical license notices, package identifiers, and source paths retain their original names where applicable.

**Audit date:** 2026-12-23  
**Status:** INCOMPLETE — no commercial deliverable has been cleared for customer transfer.  
**Adopted business model:** open source + paid services; no paid proprietary software release is authorized.

## 1. Model and scope

The project owner selected an open-source + paid-services model on 2026-12-18. This decision supersedes earlier internal plans that described a fully proprietary, closed-source SDK as the target model.

The repository-root LICENSE and Python package metadata declare MIT for project-owned material. MIT permits commercial use, modification, and redistribution subject to its terms; it does not provide exclusivity over MIT-covered code. At the reviewed baseline, root NOTICE pointed to the obsolete `sentience/` path. This remediation branch corrects the path and records the source files whose headers expressly state Apache-2.0; neither documentation change alters a license grant. The Unity package has its own proprietary LICENSE/NOTICE, and its relationship to the root MIT grant, historical Apache-2.0 grants, public source availability, and prior distributions remains unresolved. The Unity package LICENSE previously referred to a nonexistent “project-wide proprietary policy” in the root LICENSE; this branch corrects that inaccurate cross-reference and explicitly records the conflict without changing the package's license grant. Do not claim the entire repository or Unity package is uniformly open source or exclusively proprietary until qualified review resolves the rights boundary. Third-party components, bundled binaries, assets, and separately noticed files retain their own terms.

Revenue is intended to come from integration, custom adapters, engineering/customization, maintenance/support, training, and consulting—not from restricting access to MIT-covered source.

## 2. Verified licensing signals

The following files were read from the repository's default branch during the audit. GitHub's repository metadata currently reports license `NOASSERTION`, which is consistent with the presence of materially different component-level notices and should not be represented as a single repository-wide SPDX license:
- Root `LICENSE`: standard MIT grant for project-owned material, with third-party components remaining under their own terms.
- Root `pyproject.toml`: declares MIT and the MIT license classifier.
- Unity package `SentienceCognitiveAI/LICENSE`: package-level proprietary notice for new distributions, while its history records a previous Apache-2.0 license grant. The current package notice does not independently establish that the rights holder can withdraw or supersede every prior grant.
- Unity package `package.json`: `SEE LICENSE IN LICENSE`.
- Unity package `NOTICE`: product identity and third-party notice boundary.

These are distinct licensing signals. Do not assume the Unity package notice overrides root MIT grants, historical file-level licenses, or rights already granted to recipients. Do not remove or rewrite existing license notices as a shortcut.

## 3. Declared dependency inventory (not a complete SBOM)

The current repository metadata separates base dependencies from optional profiles and the MCP integration:

| Scope | Declared packages |
|---|---|
| Root Python base | No runtime dependencies in `pyproject.toml` (`dependencies = []`) |
| Root web extra | `fastapi>=0.110`, `uvicorn[standard]>=0.27`, `httpx>=0.24` |
| Root development extra | `pytest>=7.0`, `numpy>=1.24`, `scipy>=1.10`, `matplotlib>=3.7`, `httpx>=0.24` |
| Root symbolic-benchmark extra | `numpy>=1.24,<2`, `scikit-learn>=1.3,<1.6`, `gplearn>=0.4.2` |
| Root semantic / physics3d extras | `sentence-transformers>=2.6`; `mujoco>=3.1` |
| Root head-to-head extra | `thespis-sdk==0.6.0` (Python >=3.12), `ghocentric-ghost-engine==1.12.0` |
| Separate MCP package | `burhan>=2.0.0`, `mcp>=1.30.0,<2.0.0`, `uvicorn>=0.31.1`, `cryptography>=42.0` |
| Build / test files | Root `hatchling>=1.18.0`; MCP package `hatchling>=1.25`; `requirements.txt` contains `fastapi>=0.115,<1.0`; `requirements-dev.txt` lists pytest, numpy, scipy, matplotlib and httpx |

These are declared inputs, not a resolved dependency graph or license determination. The root package's base installation is distinct from optional extras, the requirements files, and the separately packaged MCP integration. Transitive dependencies, platform-specific native components, Unity/Godot engine dependencies, and licenses for each supported installation profile still require resolution and review.

The repository contains `.github/workflows/commercial-sbom.yml`, which can generate SPDX JSON for the repository and Unity package on manual dispatch. Its presence does not prove a successful run or a reviewed SBOM; no successful run was verified in this pass.

## 3B. Unity customer archive notice correction

The Unity customer archive includes the SentienceDemo project, including two scripts with explicit Apache-2.0 headers. The archive assembly workflow now copies `LICENSES/Apache-2.0.txt` into `LICENSE/Apache-2.0.txt`, and `LICENSES/THIRD_PARTY.txt` lists those two example scripts and the included license text. This corrects a concrete notice-packaging gap in the previous archive workflow. The correction has not yet been verified against a freshly generated customer ZIP and its final manifest; do not treat the archive as released or cleared solely because the workflow source changed.

## 3A. File-level license-header findings

A targeted repository code search identified eighteen source files whose headers expressly state Apache License 2.0: Godot addon and demo sources, plus two Unity demo scripts. The file list is recorded in the corrected root `NOTICE` on this remediation branch. The baseline tree did not contain a separate Apache-2.0 license text; `LICENSES/Apache-2.0.txt` has now been added on this branch to accompany those existing headers. This does not establish the legal identity or authority of the named licensor, the origin of every file, or any assignment of rights. It does not relicense other files.

The Unity archive inventory `LICENSES/THIRD_PARTY.txt` is explicitly scoped to the generated Unity customer archive. It must not be treated as a repository-wide dependency or rights inventory.

## 4. Rights and provenance work still required

- Confirm authorship, assignment, and ownership for every source file, asset, document, benchmark, and historical contribution included in a specific customer deliverable.
- Review all historical MIT, Apache-2.0, AGPL-3.0, and other file-level notices individually.
- Verify provenance and licensing for the bundled native binary `Plugins/x86_64/libsentience_core.so`, including build inputs and embedded third-party components.
- Produce dependency inventories/SBOMs for Python, native C++, Unity, and each customer deliverable.
- Review dependency licenses and preserve all required third-party notices.
- Inspect the exact archive or source patch to be transferred; document its component-by-component license basis.
- Review repository history, prior release assets, package registry uploads, and historical distribution records.
- Obtain qualified legal review of the customer service agreement and IP clauses before any paid engagement that transfers code or other project materials.

## 5. Customer-service IP boundary

A service contract must distinguish:
- Pre-existing SENTIENCE code and materials, which remain under their existing licenses.
- Third-party components, which remain under their upstream licenses.
- Customer-owned code, assets, and confidential information.
- New code or documentation created during the engagement, with ownership and license explicitly agreed before work starts.

Do not promise exclusive rights to MIT-covered code. Do not silently change the license of contributions or customer deliverables. Any separately licensed component requires a documented rights basis and a separate, explicit project decision.

## 6. Technical distribution constraints

- A Unity package containing C# source files is source distribution, not compiled-only distribution.
- A compiled package requires a verified build pipeline for managed assemblies and native binaries for each declared target platform.
- Verify the native library's provenance and target-platform compatibility.
- Do not include secrets, development-only files, tests, unapproved assets, or unrelated Agent Brain preview material in customer deliverables.
- Record checksums, SBOM, supported versions/platforms, known limitations, and reproducible acceptance evidence for each package.

## 7. Release and engagement rule

No paid proprietary software release, exclusive license, or closed-source package is authorized under the adopted model.

Before a paid service engagement transfers source, binaries, assets, or other project materials, the exact deliverables must have a documented rights basis, third-party terms must permit the planned use, and the customer agreement must receive qualified legal review. A service engagement that consists only of advice or discovery still requires appropriate contracting and business authorization.

Customer contracts, payment collection, invoicing, tax obligations, and legal commitments must be handled by an appropriately authorized adult operator, with qualified legal/accounting review. This repository audit does not establish that such an operator or operational setup is in place.

## 8. License-history evidence and unresolved legal boundary

The repository history records an Apache-2.0 license file being added to the standalone Unity package (commit `716b189bdd457aed5f0bd36376a4172fd3983d69`) and a later commit replacing that package license with a proprietary notice (commit `c404ca28ee4a32a601d4ad821ed6fe5c529b0348`). The later commit records a rights-holder representation that the package rights were wholly owned and that proprietary designation for new distributions was authorized. That recorded representation is not independent proof of chain-of-title, contributor assignment, or the scope of any grants already made. Preserve the Apache-2.0 history and assess prior recipients' rights separately; do not infer that a later repository commit extinguished them.

The root MIT license and nested proprietary package notice remain conflicting licensing signals. The adopted product direction is to make MIT the intended future Unity-package license, but only if file-level ownership/contributor review, evidence of relicensing authority, historical-distribution review, and qualified legal advice confirm that grant is valid. Until then, this audit intentionally changes neither license grant nor package metadata. Preserve prior Apache-2.0 rights and any other grants already made.

## 9. Prior audit and CI observations

Earlier audit records and workflow observations are historical. A CI success does not establish chain-of-title, dependency compliance, binary provenance, or legal clearance. Likewise, runner startup failures with no executed steps are not source-code test failures. Recheck the exact current workflow before making a fresh validation claim.

## 10. Project owner and author declaration

**Declared project owner and author:** Emad koso.

The project owner identifies Emad koso as the author and owner of BURHAN project materials for which he claims ownership. The owner states that supporting authorship and ownership evidence can be provided when required. This records the owner's declaration; it is not an independent file-by-file chain-of-title verification and does not override third-party licenses, historical grants, or separate package terms.

## 11. Runtime-vendor comparison — verified 2026-12-23

The `runtime_vendor/burhan/` directory is actively loaded by `api/index.py`, which prepends `runtime_vendor/` to `sys.path` before importing the original UniversalAgentBrain runtime. A repository code search located this loader. It is therefore not safe to classify the subtree as unused or delete it as cleanup.

A content comparison against the primary `burhan/` package found one byte-identical module (`agent_storage.py`, same blob SHA `5cb813a6d98703e07bc57b45a27ebd9df40bce86`), while `semantic_embeddings.py`, `tii.py`, `universal_agent.py`, and `__init__.py` differ. The differing files are distinct snapshots, not duplicates suitable for automatic deletion or overwrite. `tii.py` differs in fetched content length (33,967 vs. 63,782 characters) and `universal_agent.py` differs (63,051 vs. 117,707 characters).

**Rights-audit consequence:** both code lineages require separate origin/history review until their relationship is established. The vendored copy must be traced to its first appearance and compared against the then-current primary package and any external upstream source. The API runtime's distribution/deployment history must also be inventoried. No file was deleted or synchronized as part of this audit.

**Next action:** preserve the isolated runtime, identify its source commit and release lineage, then choose an explicit migration or long-term pinning policy. Add parity checks only for modules intended to remain identical; do not impose parity on intentionally version-pinned legacy modules.

## 12. Runtime-vendor Git lineage evidence

GitHub path-history results identify `3f8e456dc772976daab7e139d3837a196bcc12f7` (2026-12-13) as the commit introducing the hosted SENTIENCE Personal API together with its vendored runtime. Its message explicitly describes the runtime as vendored; GitHub marks its signature verified and records `Emadkoso` as the author metadata. Commit `7a69afc3b3a134fa7fdad549e23b37cdd7dc08d5` (2026-12-18) is the BURHAN identity migration that moves the package path to `runtime_vendor/burhan/`; GitHub also marks that signature verified and records `Emadkoso` as author metadata.

This narrows the Git provenance question: the vendored runtime has a recorded introduction and rename lineage in the owner's signed repository history. It does not independently establish the legal rights basis for every line or prove that no external material was incorporated. The two commit diffs and any referenced upstream sources remain part of the file-level review.

## 13. Build and archive verification — workflow run 51406323250

The PR workflow completed Linux and Windows x86_64 native builds and Unity package/customer archive assembly successfully. On both platforms the C ABI consumer test passed 1/1 and the Python native-core test file passed 8/8. Linux exported-symbol validation passed with the expected 19 `sentience_` text exports only.

The downloaded customer ZIP was inspected: SHA-256 `ff3c70a6198022a3228cc64ec32cccf3a9aa4eea2cb171b955f7cb766682e648`; 103 manifest lines, 101 checksum entries, zero checksum failures. `LICENSE.txt`, `LICENSE/THIRD_PARTY.txt`, and `LICENSE/Apache-2.0.txt` are present. The third-party inventory lists the two Unity demo files carrying Apache-2.0 headers and references the Apache license text included in the archive. The ZIP contains the freshly built Linux ELF and Windows PE32+ native libraries.

Linux build provenance: SHA-256 `d8df79c892efd1b86403a305cec76e3c7ee1147132b47a9916d794434c9d13db`, 110,872 bytes; GCC 11.4.0; CMake 3.31.6; source commit `4fc7b5fd61c0cf3a8155f54259fc2a0649d77fae` (GitHub PR merge-test commit). The tracked Linux binary is 111,824 bytes (Git blob `553a2106bef99b4ca7ac4a41782749c5fcc1ddc3`) and is distinct from the CI-built artifact. The assembler uses fresh explicit build outputs, so the customer ZIP does not silently reuse the committed binary.

The Windows provenance artifact initially lacked compiler-version data because the workflow relied on environment variables that were empty on the runner. Commit `1a6ea82bf5dadfa021df82572e4dd27a907fd4b2` corrects this by extracting the CMake generator/compiler path from `CMakeCache.txt` and capturing `cl.exe /Bv`; this correction is not yet validated by a subsequent run.

The commercial SBOM workflow was not run; no SPDX output has been inspected. Full file-level origin and license review, historical distribution/recipient analysis, upstream-source verification, Unity Editor/PlayMode and Windows Player acceptance, macOS support, and qualified legal review remain open. Therefore this validation proves a successful CI build and a checksummed archive, not commercial/legal clearance.


## 14. SPDX SBOM generation and inspection — workflow run 51407806794

The commercial SBOM workflow was enabled for relevant pull requests and completed successfully on 2026-12-23 for head commit `e46e9421b25c1e2e6cc08bc29dfa60bc60ad76dd`. Artifact `sentience-sbom-c312ba8ee8a0fd19ca4882a092bab1e2cf64eda8` (artifact ID `17694966383`; archive SHA-256 `33e33b4dbd5114198da381adac7485a7dbc290c4f5447cff388b2a536a0589c3`) contains two SPDX-2.3 JSON files and a SHA256SUMS file.

- Repository source SBOM: 74 packages, 29 files, 147 relationships; all 74 package entries have `NOASSERTION` for `licenseDeclared`, `licenseConcluded`, and `downloadLocation`. All 29 file entries have `NOASSERTION` for file license information and conclusion.
- Unity package SBOM: 1 package, 1 file, 1 relationship; package declared/concluded license and download location are all `NOASSERTION`, as is the file license information.
- Source SBOM SHA-256: `d1be61a8cc890ae92dc5ae1b0f18e133c5ebd880eaa2497cdbc5dabc055e1125` (142,180 bytes).
- Unity SBOM SHA-256: `67f1cad1bccbf88885ff0373593e0f3aa922cf06fe771fb708b87757236e43d7` (1,270 bytes).

**Interpretation:** SPDX generation and JSON validation succeeded, but these outputs are not a resolved dependency/license inventory and do not clear any package for commercial distribution. They expose unresolved package and file licensing fields. Python optional dependency profiles, the separate MCP integration, Unity modules, native components, assets, and vendored runtime still require an installation-profile-aware inventory and manual review. Do not report SBOM/license clearance as complete.

The Windows compiler-capture correction is now in the workflow on the current PR head, but its fresh native build/provenance run is still pending. Full file-level origin review, historical recipient review, Unity Editor/PlayMode and Windows Player acceptance, macOS support, and qualified legal review remain open.


## 15. Fresh Windows compiler provenance and final Unity archive — workflow run 51409599446

The corrected native workflow completed successfully on 2026-12-23 for both Linux and Windows x86_64, then assembled the Unity package and customer archive. The PR workflow run used source commit `2d7f4b40b9ce4980cf137a8c8f36caf978464f59` (the GitHub pull-request merge-test commit recorded in both provenance artifacts).

**Linux native artifact**
- SHA-256: `d8df79c892efd1b86403a305cec76e3c7ee1147132b47a9916d794434c9d13db`; compiler GCC 11.4.0; CMake 3.31.6.
- C ABI consumer test: 1/1 passed; Python ctypes/native-core tests: 8/8 passed; Linux exported-symbol validation passed.
- ELF build ID: `92447e60c7fee4f9c80dc730255ed8900510b472`.

**Windows native artifact**
- SHA-256: `50dee4a766274b1de1044a8a7b9cd73cebb4a5b325cc556b529f7f7296408806`; size 192,000 bytes.
- Compiler: MSVC 19.44.35230.0; CMake 3.31.6; generator Visual Studio 17 2022.
- The compiler version output was captured from the generated `CMakeCXXCompiler.cmake` metadata. The `cl.exe /Bv` invocation returns exit code 2 when called without a source file, but its output contains the complete MSVC version banner and component versions; the workflow validates that banner and records the exit code rather than treating it as missing metadata.
- C ABI consumer test: 1/1 passed; Python ctypes/native-core tests: 8/8 passed.
- The Windows DLL's SHA-256 exactly matches the SHA-256 recorded in its provenance artifact.

**Unity customer archive**
- Outer artifact SHA-256: `c3799a25b75e1eae3c2011e2d3a77a766c4d5edb73ddb4b001182699ee25be4e`.
- Nested customer ZIP SHA-256: `9397da92f5f4165f8518f1509e441e193e8f596d6570256bf7edef42354bf764`.
- `FILE_MANIFEST.txt`: 103 lines; `SHA256SUMS.txt`: 101 entries; independent verification after normalizing the archive's `./` path prefixes found zero checksum failures.
- The archive includes `README_QUICKSTART.txt`, `LICENSE.txt`, `LICENSE/THIRD_PARTY.txt`, and `LICENSE/Apache-2.0.txt`.
- The Linux library inside the archive matches the Linux provenance SHA-256 above; the Windows DLL inside the archive matches the Windows provenance SHA-256 above.

**Scope limitation:** this verifies the CI-built binaries, provenance records, and packaged file checksums. It does not establish reproducible builds, Unity Editor/PlayMode acceptance, a Windows Player acceptance run, macOS support, a resolved license SBOM, complete file-level origin clearance, historical recipient clearance, or qualified legal clearance. The archive README explicitly states the unperformed Unity tests and unsupported macOS target. Commercial/legal readiness therefore remains AMBER/blocked.
