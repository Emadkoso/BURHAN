# BURHAN — Preliminary Rights Register (Evidence Snapshot)

**Status:** PRELIMINARY / INCOMPLETE — not a legal opinion and not customer-transfer clearance.  
**Reviewed ref:** `main` at `a4efd596a13b293f3405de8c4ac66205f4a1dff4`  
**Tree observation:** 723 entries, including 617 blobs, from the recursive Git tree at the reviewed commit.  
**Purpose:** record the first evidence-backed rights boundaries and block unsupported ownership or distribution claims.

## 1. Executive result

The repository is **not cleared for exclusive/proprietary sale or customer transfer**. The highest-risk boundary is the Unity package and its native runtime:

1. The root repository declares MIT for project-owned material.
2. The Unity package carries a nested commercial/proprietary customer license.
3. The Unity package history shows an Apache-2.0 license file added on 2026-12-12 and replaced by a proprietary notice on 2026-12-14. The proprietary commit says historical Apache-2.0 rights are not retroactively revoked.
4. A Unity/native integration commit on 2026-12-16 records the GitHub account **Rashed M Omar** as author and **Claude Opus 5.5** as co-author. The repository owner has clarified that the Rashed account is his brother's account, which he personally used once for this work; this audit therefore does **not** treat that account name as evidence of a separate human contributor. The commit message says it builds the native core and wires Unity and Godot. The AI-assisted contribution and the actual work/review history still require evidence; Git metadata alone does not settle authorship or rights.
5. The current rights audit itself says no commercial deliverable has been cleared for customer transfer.

**Immediate control:** do not sell, sublicense, promise exclusivity over, or transfer the Unity source package or bundled native binary as a cleared commercial deliverable. Preserve the current licenses and Git history.

## 2. Preliminary register

Status meanings:
- **RED** — do not include in an external customer bundle or represent as exclusively owned until the specific blocker is resolved.
- **AMBER** — evidence or scope is incomplete; no blanket ownership or compliance claim.
- **GREEN** — not assigned in this preliminary pass. No repository-wide or package-wide GREEN determination is made.

| Component / path | Evidence observed | Preliminary status | Required closure evidence |
|---|---|---:|---|
| Root `LICENSE` | MIT grant, explicitly limited to project-owned material; copyright line names Emad Koso. | AMBER | File-level map of which files are actually project-owned; contributor/contractor records; confirm no conflicting file-level terms. |
| Root `NOTICE` | Describes a Unity exception, but names the old path `sentience/bridges/unity/SentienceCognitiveAI/`; current tree path is `burhan/bridges/unity/SentienceCognitiveAI/`. | AMBER | Correct path in a separately reviewed documentation change; verify every referenced notice and archive path. |
| `pyproject.toml` | Declares package author Emad Koso and MIT. | AMBER | Trace package files and copied/vendored code to authors and license basis; metadata is not proof of authorship or assignment. |
| Unity package source: `burhan/bridges/unity/SentienceCognitiveAI/**` | Package has nested commercial license and NOTICE; 19 C# headers were reported changed in the proprietary relicensing commit. Earlier package license history contains Apache-2.0. | RED for exclusive/proprietary transfer; AMBER for file-level open-source map | Per-file history and authorship; verify the repository owner's account-use clarification and the actual AI-assisted work/review history; review applicable tool terms; prior recipient/distribution analysis; counsel-approved license map. |
| Unity package `LICENSE` and `NOTICE` | Name Emad Koso as licensor/copyright holder only for material owned or controlled by him; claim an additional paid commercial grant. | RED for commercial sale pending proof/review | Establish licensor's rights in every covered file and authority to grant these restrictions; counsel review; do not treat the notice itself as proof. |
| Historical Unity Apache-2.0 grant | Commit `716b189bdd457aed5f0bd36376a4172fd3983d69` added Apache-2.0 package license on 2026-12-12. Commit `c404ca28ee4a32a601d4ad821ed6fe5c529b0348` replaced it with proprietary text on 2026-12-14. | RED for any claim that old grants were withdrawn | Identify exact files/versions distributed under Apache-2.0, recipients and dates; preserve the grant and required notices; counsel to assess future distribution boundaries. |
| Unity/native/Godot integration contribution | Commit `df7d3ea41b8ed1f7164bde1326ec0a2705fe5d01` (2026-12-16) records Rashed M Omar as Git author and Claude Opus 5.5 as co-author. The repository owner states that the Rashed account belongs to his brother and was used personally by the repository owner once for this work; do not classify this account label as a separate contributor without contrary evidence. The commit changes native build, Unity package, and Godot integration material. | AMBER pending AI-assisted work/provenance review; not RED merely because of the Rashed account label | Preserve this clarification; map exact changed files; document which work was AI-assisted, what the repository owner authored/reviewed/modified, and the applicable tool terms. GitHub account metadata alone does not establish the human author or transfer rights. |
| Native core source: `burhan/core/native/**` | Current tree contains CMakeLists, Makefile, C ABI header, C++ source/header, and C consumer test. History includes a commit whose Git author field is Rashed M Omar and whose message records Claude Opus 5.5 as co-author; the repository owner clarifies the account was used personally by him once. | AMBER pending per-file provenance and AI-assisted contribution review | Map each native file to first commit; document the owner's actual authorship/review and AI assistance; inspect headers and third-party code; produce native SBOM and build provenance. |
| Committed Linux binary: `burhan/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so` | 111,824 bytes; Git blob `553a2106bef99b4ca7ac4a41782749c5fcc1ddc3`; path history currently shows one commit, the 2026-12-18 identity migration. | RED for customer redistribution until provenance is tied to this exact blob | SHA-256; identify source commit/build inputs/toolchain; compare against a reproducible build; inspect dynamic dependencies and embedded notices; confirm redistribution rights. |
| Windows native DLL | Not present as a committed file in the reviewed tree; current workflow builds it from source and places it in the generated customer archive. | RED for customer archive until build artifact provenance and source rights are cleared | Preserve workflow run/artifact, source SHA, compiler/toolchain, SHA-256, dependency scan and rights review for the exact generated DLL. |
| `LICENSES/THIRD_PARTY.txt` | Inventory describes the Unity customer archive and known Unity modules/native files; explicitly says it is not a legal opinion. | AMBER | Generate resolved SBOMs and scan actual archive contents, including transitive/native/platform dependencies, assets, fonts, images and samples. |
| Unity package build/archive workflow: `.github/workflows/native-cross-platform.yml` | Builds Linux/Windows native libraries, assembles Unity package and customer ZIP, copies root license, Unity license and third-party inventory, and emits manifest/checksums. | AMBER | Retain exact workflow run, ZIP, manifest, checksums and artifact; verify archive contents and that every shipped path is covered by the rights register. Workflow execution is not rights clearance. |
| `runtime_vendor/burhan/**` | Repository map identifies a separate vendored copy/path and warns that its relationship to `burhan/**` must be audited before consolidation. | AMBER | File-level diff/provenance against primary package; identify source origin, license, version and consumers. Do not delete or merge copies based on similarity alone. |
| Examples, media, benchmarks, reports and other assets | Recursive tree contains many non-code files; this pass did not inspect all 617 blobs or external release assets. | AMBER | Complete file-level inventory for the exact deliverable; trace image/media/model/data origins and third-party terms. |

## 3. Contribution-history evidence

### Unity package path history

- Current path history query returned 11 commits, with the visible author identity Emad Koso / Emadkoso.
- The historical path `sentience/bridges/unity/SentienceCognitiveAI` returned 22 commits.
- Commit `df7d3ea41b8ed1f7164bde1326ec0a2705fe5d01` records Rashed M Omar as Git author and Claude Opus 5.5 as co-author.
- The repository owner has clarified that the Rashed account is his brother's account and that he personally used it once for this work. Accordingly, this register withdraws the earlier inference that this Git author label indicates a separate human contributor. The commit metadata remains historically intact; no history rewrite is requested or performed.
- The co-author trailer and commit scope still warrant an AI-assistance/provenance record. This is not, by itself, evidence that a separate human owns the contribution.

### License transition

- `716b189bdd457aed5f0bd36376a4172fd3983d69`: added Apache License 2.0 to the standalone Unity package.
- `c404ca28ee4a32a601d4ad821ed6fe5c529b0348`: replaced package licensing text and changed C# source headers to proprietary wording. Its commit message records a rights-holder confirmation, but the repository commit is not the underlying signed assignment/permission evidence.
- Current package license text itself acknowledges that earlier MIT, Apache-2.0, or other grants are not revoked.

## 4. Observed documentation/package consistency issue

The root `NOTICE` points to the historical `sentience/bridges/unity/...` path, while the reviewed current tree places the package under `burhan/bridges/unity/...`. Treat this as a documentation accuracy defect, not as proof that the package is or is not owned.

The Unity archive workflow deliberately copies `LICENSES/THIRD_PARTY.txt` to the generated archive path `LICENSE/THIRD_PARTY.txt`. Preserve that mapping when reviewing the actual ZIP; do not confuse the repository path with the generated archive path.

## 5. What this pass did not establish

- It did not inspect every file header or every blob in the 617-file tree.
- It did not inspect all Git branches/tags, submodules, historical release archives, package-registry uploads, itch.io transfers, customer copies, or private agreements.
- It did not establish the full authorship/review history or applicable terms for AI-assisted portions of the integration commit.
- It did not establish the applicable terms for AI-assisted contributions.
- It did not generate a resolved SBOM or reproduce the committed native binary.
- It did not establish that all public source is exclusively owned by one person.
- It did not provide legal advice or a final Jordanian-law opinion.

## 6. Next evidence-gathering order

1. Record the repository owner's clarification about the Rashed account in the project evidence log; document which parts of the integration commit were AI-assisted, personally authored, reviewed, or modified, and review the applicable tool terms.
2. Extract complete per-file history for the Unity package, native core, vendored runtime, and customer archive inputs; map first appearance and all contributors.
3. Reconcile all historical Apache-2.0 distributions and any other file-level MIT/AGPL/proprietary notices with actual release/recipient records.
4. Generate and review the exact customer ZIP manifest, SBOM, native binary hashes and reproducible build provenance.
5. Complete the repository-wide asset and dependency register for each intended deliverable.
6. Have qualified Jordanian IP counsel review the evidence and proposed license/distribution map before any customer transfer or legal representation.

**Release gate:** until those steps are complete, keep the Unity commercial archive and any bundle containing unresolved files on hold. No license file, copyright header, repository visibility setting, or Git commit can substitute for the missing evidence.
