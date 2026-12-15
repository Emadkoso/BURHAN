# SENTIENCE IP, License and Release-Content Audit

**Review baseline:** `main` at `35000714255f22274767dd65f1129b1d239aacd4` (2026-12-16)  
**Working branch:** `enterprise-readiness/v1.5.1-rc.1`  
**Status:** INCOMPLETE — preliminary repository inventory and distribution-path remediation; not a legal opinion and not a clean-room certification.

## Executive result

The repository currently declares a proprietary intent, but the available evidence does **not** establish that every file, asset, binary, contributor contribution, dependency, or historical release can lawfully be distributed under one proprietary license. Do not market the whole repository or any release artifact as exclusively proprietary until the open provenance items below are closed.

The root `LICENSE`, `NOTICE`, and `LICENSE-COMMERCIAL.md` are deliberately qualified. Preserve those qualifications. The commercial agreement is explicitly a draft and requires qualified legal review before customer execution.

## Inventory scope and limits

- The default branch tree contained 355 entries at the reviewed commit.
- The tree includes Python, C++ source and C ABI headers, C# Unity package sources, GDScript/Godot sources, Unreal community sources, examples, benchmarks, tests, documentation, media, and a bundled Linux x86_64 shared library.
- This is a repository-tree and selected-file review. It is **not** a complete scan of every file header, Git history, submodule, binary section, external release asset, package registry upload, or recipient copy.
- No claim is made here that every contributor has assigned rights or that every dependency is compatible with the intended commercial distribution.

## Rights and license register

| Area / path | Evidence observed | Current classification | Required action |
|---|---|---|---|
| Root `LICENSE` | Proprietary notice limited to SENTIENCE-owned material; explicitly preserves third-party and historical rights | Qualified project-level notice | Keep qualification; do not expand scope without chain-of-title evidence |
| Root `NOTICE` | Warns that historical source may contain Apache-2.0, AGPL-3.0 or other file-level terms | Third-party / historical notice | Retain and reconcile against file-level inventory |
| `LICENSE-COMMERCIAL.md` | Calls itself a draft; license scope depends on rights held or authorized; no final fees, warranties, liability or governing law | Draft agreement only | Obtain qualified legal review; do not offer as executed terms |
| `docs/RIGHTS_AUDIT.md` | Records prior Unity package relicensing based on rights-holder representation; explicitly says this is not independent chain-of-title verification | Partial rights evidence | Verify source/assets/history and retain the prior-copy qualification |
| `sentience/bridges/unity/SentienceCognitiveAI/LICENSE`, `NOTICE`, `package.json`, 19 C# files | Existing audit records proprietary alignment after owner confirmation | Rights-holder representation, not independent audit | Check every file header, assets, bundled plugins and historic copies |
| `sentience/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so` | Binary is present in the repository tree; provenance is still listed as unresolved in RIGHTS_AUDIT | Unverified binary | Rebuild from reviewed source, record build inputs/toolchain/hash, inspect linked/embedded components, or exclude from any commercial artifact |
| `pyproject.toml` | `LicenseRef-SENTIENCE-Proprietary`; optional `sentence-transformers`, pinned `thespis-sdk`, and `ghocentric-ghost-engine` extras | Metadata only; not ownership proof | Generate versioned SBOM and license notices for each selected extra |
| Python runtime and `runtime_vendor/sentience/` | Both first-party-looking runtime paths are present; provenance/duplication and individual headers have not been fully verified | Ownership review open | Establish source origin, authorship, copy history and whether vendored code is duplicated or independently licensed |
| C++ core and public C ABI | `sentience/core/native` contains C++17 source, header, Makefile and consumer test | Source inventory located; rights not independently established | Review all headers and dependencies; publish only an approved ABI surface |
| Godot and Unreal community integrations | GDScript, C++ and project assets exist under community paths | Source-level integrations; separate rights review required | Audit every header, plugin dependency, asset and upstream source |
| Examples, tests, benchmarks, results and docs | Many independent files and generated result artifacts are present | Provenance not exhaustively checked | Run full header/license scan and document generated-vs-authored origin |
| Historical archive | `archive/STORE_PAGE.md` contains superseded commercial and benchmark claims | Historical content, not current product evidence | Keep in Git history; exclude from customer evaluation package and current sales claims |

## Dependency and distribution notes

1. Base Python project dependencies are empty in `pyproject.toml`; optional extras are not dependency-free. In particular, the `semantic` and `head-to-head` extras must not be silently bundled into a customer binary without their own license review.
2. `requirements-dev.txt` is a development environment list, not a production SBOM.
3. The native shared object is a binary provenance gate. A filename and presence in Git do not establish its build origin or license composition.
4. Unity/Godot/Unreal source trees may have engine-specific or third-party dependencies that are not captured by the Python package metadata.
5. No complete historical Git scan, external release asset scan, PyPI/TestPyPI artifact scan, or binary SBOM is asserted by this document.

## Distribution cleanup performed in this branch

- The release-candidate packaging script no longer adds the historical `archive/` directory to the candidate package.
- The script also explicitly excludes generated `results/` and root `audit_tests.log` from the candidate package input set.
- `LICENSE-COMMERCIAL.md` is included alongside `LICENSE` and `NOTICE`, so its draft status and limitations travel with the candidate package.
- The repository history is not rewritten or deleted. Historical material remains available in Git; it is simply not part of the current candidate archive.

These changes reduce accidental distribution of stale sales copy. They do not resolve ownership or third-party license questions.

## Release blockers

- [ ] Complete file-by-file license/header scan across all 355 tree entries, including assets and nested package files.
- [ ] Verify contributor identity, authorship, assignments and permissions for all included material.
- [ ] Establish provenance and rebuildability of the bundled native binary; generate native SBOM.
- [ ] Generate Python SBOM and license report for base and each supported optional extra.
- [ ] Audit Unity, Godot and Unreal dependencies and all bundled media/assets.
- [ ] Inspect full Git history, tags, release assets and package-registry distributions for prior license grants and copied third-party code.
- [ ] Verify that the final public evaluation package contains only approved files and includes all required notices.
- [ ] Obtain qualified legal review of the final commercial agreement and distribution model.
- [ ] Run a clean release build and inspect its complete file manifest and checksums.

## Permitted external statement at this stage

> SENTIENCE is being prepared for a proprietary commercial distribution model. The repository includes a qualified proprietary notice, but a complete file-level rights, dependency, binary-provenance and historical-distribution audit remains in progress. Commercial terms are a draft pending legal review.

Do not state “100% proprietary,” “all IP owned,” “AGPL-free,” “fully cleared,” or “legally ready for enterprise distribution” until the corresponding evidence is recorded and reviewed.
