# SENTIENCE — Commercial Technical Audit (Source, Binary, SBOM)

**Audit date:** 2026-12-18  
**Audited baseline:** `main` at `5bd61803be3d32a309e1ab0ad46af2a386c1a988`  
**Scope:** repository tree, Unity package, native build definitions, CI workflows, declared dependency manifests, and available Git history.  
**Disposition:** **NOT CLEARED**. This is a technical evidence report, not a legal opinion or proof of ownership.

## Executive findings

1. The tracked Linux Unity plug-in is a real ELF64 x86-64 shared object, but its provenance is not tied to the current native source by a reproducible build record.
2. Its embedded compiler marker is GCC 13.3.0 from Ubuntu 24.04, while the current native CI Linux build runs on Ubuntu 22.04. This difference does not prove the binary is wrong, but it prevents treating the current CI workflow as evidence of how the committed binary was built.
3. The current Unity package assembler copied the checked-in package tree and only replaced native libraries when build paths were supplied. A local invocation omitting the Linux build could therefore silently package the old checked-in binary. This PR adds a fail-closed guard and regression tests.
4. Dependency declarations are present, but the repository does not contain a complete lockfile set. Optional Python extras and the external Godot `godot-cpp` checkout are not fully resolved by the manifests. A generated source SBOM is useful inventory evidence, not a complete transitive dependency/license clearance.
5. The current native workflow builds Linux and Windows and assembles a Unity tarball from those CI-built outputs. macOS is explicitly deferred. The separate release-validation workflow builds Python distributions and does not itself publish a GitHub Release asset or PyPI package.
6. The repository has a root MIT license and a separately noticed Unity package with a proprietary license. The Unity package's relationship to the root grant and historical Apache-2.0 distributions remains unresolved. This PR does not change any license or notice.

## 1. Tracked Linux binary — observed facts

Path: `sentience/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so`

- Git blob SHA: `553a2106bef99b4ca7ac4a41782749c5fcc1ddc3`
- Size: 111,824 bytes.
- ELF identification: ELF64, little-endian, shared object, machine `EM_X86_64` (62).
- GNU build ID: `e3944dea927432804ce99fc4681734a8467b3186`.
- Embedded `.comment` marker: `GCC: (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`.
- Dynamic dependencies observed in the ELF dynamic section: `libstdc++.so.6`, `libgcc_s.so.1`, and `libc.so.6`.

The path history identifies commit `adc4f888f8899fb0dc8321e0a3b550b316f260c3` (2026-12-12) as the addition of this binary. The available path history does not show a later replacement commit. The current `.github/workflows/native-cross-platform.yml` builds Linux on `ubuntu-22.04`, Windows on `windows-2022`, and uploads fresh build artifacts; it does not compare the checked-in Linux binary against a fresh build or record a provenance manifest for the binary already in Git.

**Conclusion:** binary integrity and source correspondence are **unverified**, not disproven. The ELF metadata and Git blob identity are observations, not proof of the source commit, compiler invocation, third-party origin, or rights to distribute it.

## 2. Fail-closed Unity assembly

The assembler previously copied the package source directory, including its tracked Linux shared object, and replaced a native plug-in only when the matching `--linux`, `--windows`, or `--macos` argument was supplied. That made a partial local assembly capable of carrying forward a stale checked-in binary without an explicit warning.

This PR changes the assembler to refuse that case: if a native binary is already present in the source package, the corresponding fresh build artifact must be supplied. Source-only packages without prebuilt native binaries remain assemblable. The CI Unity assembly already supplies the Linux and Windows build outputs.

This guard reduces accidental stale-binary distribution; it does not retroactively establish the provenance of the tracked file.

## 3. Build and release evidence

- Native CMake target: C++17 shared library plus C ABI consumer test.
- Current native workflow matrix: Linux x86-64 and Windows x86-64. Its own header says macOS is deferred.
- Unity tarball assembly: uses the CI-built Linux and Windows libraries and checks Unity `.meta` files.
- Native build artifacts: currently retained by Actions for 30 days.
- Release validation workflow: builds Python source and wheel distributions, uploads them as an Actions artifact for 14 days, and does not create a GitHub Release asset or publish to PyPI.
- The release workflow's artifact is a CI artifact, not a durable customer download channel.

This PR adds Linux/Windows build provenance artifacts to future native workflow runs: source commit, toolchain/build version data, binary SHA-256, and ELF build ID where available. These future records will not prove the historical build of the already-committed binary.

## 4. Dependency and SBOM coverage

### Declared Python inputs

- `pyproject.toml`: project runtime `dependencies = []`.
- Optional `dev` extra: pytest, NumPy, SciPy, Matplotlib, httpx (version lower bounds, not a lock).
- Optional `semantic` extra: sentence-transformers (version lower bound, not a lock).
- Optional `physics3d` extra: MuJoCo (version lower bound, not a lock).
- Optional `head-to-head` extra: pinned direct Thespis and Ghost SDK versions, with a Python-version marker.
- `requirements.txt`: FastAPI version range.
- `requirements-dev.txt`: development package ranges.

### Native, Unity, and community integration inputs

- Native CMake uses the C/C++ toolchain and system Threads; the Linux ELF also dynamically references the standard C/C++ runtime libraries listed above.
- Unity package `package.json` declares no external UPM dependencies. The example Unity project separately declares Unity Test Framework and UGUI.
- The portable C# build-check project has no explicit NuGet package references.
- Godot GDExtension CMake requires an external `godot-cpp` checkout supplied through `GODOT_CPP_PATH`; the required checkout/revision is not pinned by the inspected CMake file.

The repository tree contains root and Unity-package LICENSE/NOTICE files, but no dependency lockfiles or comprehensive third-party attribution inventory. The SBOM workflow added here generates SPDX JSON inventories for the repository source tree and the Unity package tree. These are machine-generated inventories of detectable manifests/components; they do **not** resolve every optional-extra transitive dependency, replace a lockfile, prove license compatibility, or establish binary provenance. Unknown and unresolved entries still require review.

## 5. License and ownership boundary — unchanged

- Root `LICENSE`: MIT, scoped to project-owned materials within its terms.
- Root `NOTICE`: identifies the Unity package as a component-level exception.
- Unity package `LICENSE` and `NOTICE`: separate proprietary notices.
- Git history records an Apache-2.0 license file added to the Unity package in commit `716b189bdd457aed5f0bd36376a4172fd3983d69`, followed by a proprietary-license change in commit `c404ca28ee4a32a601d4ad821ed6fe5c529b0348`.

The Unity package LICENSE currently includes a cross-reference to a “project-wide proprietary policy” in the root LICENSE, while the root LICENSE is MIT. A correction is present in the separate commercial documentation PR #115 branch, but that PR is not part of this technical branch or `main` at the audited baseline. No license grant is changed here. Historical grants, contributor rights, file-level authorship, and relicensing authority still require evidence and qualified legal review.

## 6. Required closure evidence

| Gate | Current status | Evidence needed |
|---|---|---|
| Tracked Linux binary provenance | BLOCKED | Exact source commit, reproducible build inputs/toolchain, independent rebuild comparison, binary SHA-256 and build ID |
| Future native build provenance | Added, pending CI run | Successful Linux/Windows workflow artifacts tied to exact source SHA |
| Source/Unity SBOM inventory | Added, pending CI run | SPDX artifacts from Syft plus review of unknown/unresolved components |
| Resolved optional dependency inventory | BLOCKED | Lock/resolution outputs for each supported extra and customer-specific environment |
| Godot third-party dependency | BLOCKED for any Godot deliverable | Pinned `godot-cpp` revision and license review |
| Unity/root license boundary | BLOCKED | File-level chain-of-title, historical distribution review, contributor rights, qualified legal decision |
| Customer-ready Unity package | BLOCKED | All above plus clean install/build validation for exact target platforms and final archive checksum |

## Scope of this PR

- Adds a fail-closed package assembly check and regression tests.
- Adds SPDX SBOM generation workflow for source and Unity package inventories.
- Adds future native build provenance records to the Linux/Windows CI artifacts.
- Corrects the changelog's release-readiness record to distinguish the tracked historical binary from newly built CI artifacts.
- Does not change runtime behavior, binary contents, license grants, package LICENSE/NOTICE, public release assets, or `main`.
