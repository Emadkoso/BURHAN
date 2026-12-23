# BURHAN — Intellectual Property Chain-of-Title Remediation Plan

**Status:** Internal remediation plan; not a legal opinion or proof of ownership.  
**Baseline:** `main` at `a4efd596a13b293f3405de8c4ac66205f4a1dff4`.  
**Current audit:** `docs/RIGHTS_AUDIT.md` (INCOMPLETE).  
**Business direction recorded by the owner:** open source + paid services. No proprietary paid software release is authorized.

## Executive decision

Do not attempt to solve the rights problem by replacing the root LICENSE, deleting historical notices, rewriting Git history, or adding a blanket ownership statement.

The only defensible route is a **file-by-file chain-of-title and license-provenance audit**, followed by documented permission or clean-room replacement for every unresolved item, and qualified legal review of the final distribution boundary.

Until the gates in this plan are met, the project must not claim that every repository component is exclusively owned by one person, that the whole repository has one license, or that a customer deliverable is cleared for transfer.

## 1. Legal baseline requiring counsel confirmation

The Jordan Copyright and Related Rights Law, as presented in WIPO Lex (Law No. 22 of 1992, as amended), expressly includes computer programs in protected works. Its Article 6 distinguishes works created for another person and employee-created works; the applicable result can depend on written agreements and the employment facts. The law also addresses written transfers of economic rights and requires the transferred rights and exploitation scope to be specified.

This summary is an issue-spotting aid only. Counsel must verify the current consolidated Arabic text, amendments, governing law, applicable contracts, and facts before any ownership or transfer conclusion is made.

## 2. Freeze and preserve evidence

Before any licensing or source change:

- Preserve the current repository and all refs/tags/releases as an immutable audit snapshot.
- Export the full Git history and record the baseline commit.
- Preserve historical license files, notices, package manifests, release archives, package-registry uploads, and distribution records.
- Do not rewrite history, force-push, delete old tags, or remove old notices as a way to erase prior grants.
- Record hashes for every reviewed archive and binary.
- Keep credentials, personal data, customer data, and private correspondence out of the audit artifacts.

## 3. Build a complete asset and contribution register

Create one row per file or separable component. Required fields:

| Field | Required evidence |
|---|---|
| Path/component | Exact repository path and component boundary |
| Type | Source, binary, asset, documentation, model/data, dependency |
| First appearance | Commit and date |
| Authors/contributors | Git history plus external contribution records |
| Origin | Original, adapted, copied, generated, vendor-supplied |
| Existing license | Exact file-level and package-level notices |
| Third-party material | Upstream URL/version and incorporated files |
| Ownership basis | Authorship evidence, written assignment, employment/contract terms, or other documented basis |
| Distribution history | Releases, package uploads, public availability, customer transfers |
| Status | GREEN, AMBER, RED, with reason and reviewer |

Do not infer ownership solely from the repository owner, commit author, email address, or who paid for the work. A commit history is evidence of contribution, not a complete assignment instrument.

## 4. Resolve known high-risk components first

### A. Unity package

Known facts from the current rights audit:
- Root repository declares MIT for project-owned material.
- Unity package has a nested proprietary LICENSE/NOTICE.
- Package history includes an earlier Apache-2.0 license file and a later proprietary notice.
- The later notice does not by itself prove that earlier grants can be withdrawn or that every contributor assigned rights.

Required resolution:
1. Inventory every Unity source file, asset, binary, and notice separately.
2. Map each file to its first commit, author, origin, and prior published versions.
3. Identify every contributor and the legal basis for relicensing or distribution.
4. Preserve all valid historical grants and third-party notices.
5. Where rights cannot be established, obtain written permission from the relevant rightsholder or exclude and independently replace the affected material after counsel review.
6. Do not change the package license or represent it as uniformly MIT/proprietary until the above evidence is reviewed.

### B. Native binary `Plugins/x86_64/libsentience_core.so`

Required resolution:
- Identify the exact source repository and source revision used to build it.
- Locate build scripts, compiler/linker inputs, static/dynamic libraries, and embedded notices.
- Determine whether the binary is reproducibly buildable from reviewed source.
- Generate an SBOM and scan the binary/dependencies for third-party components.
- If provenance or redistribution rights cannot be established, quarantine the binary from customer bundles and rebuild a clean replacement from cleared source, or remove the feature from the deliverable.

### C. Historical license families and copied code

Review all MIT, Apache-2.0, AGPL-3.0, proprietary, and unlicensed files individually. For each adapted or copied file, preserve the source and required notices and assess compatibility with the intended distribution. Do not assume the root LICENSE overrides nested or file-level terms.

### D. Dependencies and generated assets

Generate a resolved SBOM for each deliverable, not merely a transcription of direct dependencies. Include Python transitive dependencies, native libraries, Unity packages, fonts, images, model weights, datasets, and generated assets. Record version, source, license, notices, and redistribution obligations.

## 5. Establish the contribution and ownership process going forward

Before accepting any future contribution:
- Require a written contribution agreement or a clearly documented contributor license grant, selected by qualified counsel.
- Record contributor identity and the exact contribution.
- Require contributors to confirm that they have authority to submit the contribution and disclose third-party material.
- Do not accept copied code or assets without source and license provenance.
- Keep signed agreements in a restricted legal-record location, not in the public repository.
- For contractors or collaborators, agree in writing before work begins on ownership, license, background IP, deliverables, confidentiality, and permitted reuse.

Do not backdate agreements or ask contributors to sign statements that do not match the facts.

## 6. Select and implement one coherent distribution model

The recorded business direction is **open source + paid services**. Therefore:

- Keep MIT-covered code under its existing MIT grant unless counsel and all necessary rightsholders establish a valid alternative.
- Do not advertise MIT-covered code as exclusive or sell exclusive rights to it.
- Sell services around integration, adapters, customization, maintenance, support, training, and consulting, with each statement of work defining its deliverables.
- Keep third-party components under their applicable upstream licenses.
- For any separately licensed component, document its exact boundary and legal basis; do not use a nested proprietary notice to imply ownership that has not been established.
- Do not create a closed-source commercial SDK release under the current direction without a separate explicit business decision and a complete rights review.

## 7. Customer deliverable clearance checklist

No code, binary, asset, or source bundle may be transferred to a customer until a deliverable-specific clearance record confirms:

- [ ] Exact commit/tag and archive checksum.
- [ ] File-level inventory for every included path.
- [ ] Author/contributor and ownership basis documented.
- [ ] All third-party licenses and notices included.
- [ ] SBOM generated and reviewed.
- [ ] Binary provenance and target-platform rights verified.
- [ ] Customer data and secrets excluded unless explicitly authorized and protected.
- [ ] License obligations and customer permissions accurately described.
- [ ] Background IP, customer-owned work, and newly created work separated in the agreement.
- [ ] Agreement reviewed by qualified counsel.
- [ ] Authorized operator approved contracting, invoicing, tax, and payment arrangements.

A service engagement involving only advice or discovery still requires appropriate business authorization and contracting; it must not imply that uncleared source or binaries are being licensed or transferred.

## 8. GREEN / AMBER / RED release classification

- **GREEN:** provenance and ownership are evidenced; license obligations are known; counsel has cleared the intended distribution.
- **AMBER:** likely usable but evidence, contributor permission, dependency review, or legal interpretation remains incomplete. Exclude from external bundles until resolved.
- **RED:** unknown origin, incompatible or unclear license, unverified binary, missing permission, or disputed ownership. Do not distribute; replace cleanly or obtain permission.

No repository-wide GREEN status is possible until every file in the exact deliverable has been classified.

## 9. Required audit outputs

The remediation is complete only when the project has:

1. A machine-readable file-level rights register.
2. A complete resolved SBOM for each distributable package.
3. A provenance dossier for every native binary and bundled asset.
4. Written contributor/contractor permissions where required.
5. A historical distribution and license-grant report.
6. A counsel-reviewed license and notice map for each package.
7. A repeatable release gate that blocks AMBER/RED files from customer bundles.
8. A deliverable-specific clearance record tied to an immutable commit and checksum.

## 10. Immediate stop conditions

Stop distribution and escalate for qualified legal review if:
- a contributor disputes authorship or ownership;
- an asset or binary has no verifiable origin;
- a historical license grant may cover the component;
- a dependency imposes obligations not reflected in the package;
- employment, commissioned-work, or collaboration facts are unclear;
- a customer asks for exclusivity over MIT-covered material;
- a proposed agreement transfers rights broader than the documented chain of title.

## 11. Execution order

1. Preserve repository evidence.
2. Inventory all paths and history.
3. Resolve Unity and native binary provenance.
4. Resolve contributors, assignments, and historical grants.
5. Generate full SBOMs and dependency/license reports.
6. Obtain qualified Jordanian IP counsel review and written resolution of conflicts.
7. Create a clean, rights-cleared distribution manifest.
8. Add automated release checks for license/notice/SBOM presence.
9. Only then approve a specific customer package or service deliverable.

## Final rule

A rights audit is not complete because a document says "owned by the project." It is complete only when each included component has a defensible provenance trail, a valid license/permission basis, preserved historical obligations, and a reviewed distribution scope.

## Project owner and author declaration

**Declared project owner and author:** Emad koso.

The project owner identifies Emad koso as the author and owner of BURHAN project materials for which he claims ownership. Supporting authorship and ownership evidence may be provided by the owner when reasonably required for review. This declaration records the owner's position; it does not replace applicable third-party licenses, historical grants, or documentary/legal review of any separately licensed component.
