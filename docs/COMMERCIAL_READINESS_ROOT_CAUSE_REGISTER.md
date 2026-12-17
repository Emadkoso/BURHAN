# SENTIENCE Commercial Readiness — Root-Cause Register

**Status:** BLOCKED — this register is a remediation plan, not a declaration of commercial readiness.
**Baseline:** `main` at the time this branch was created.
**Business model:** open source + paid services. No paid proprietary software release is authorized by that model.

This document separates repository defects that can be corrected in code/documentation from ownership, legal, and operational facts that require evidence outside the repository.

## P0 — Resolve the Unity/root licensing boundary

**Adopted future direction:** the project owner selected MIT as the intended future Unity-package license. This is conditional, not an immediate license change. Do not update the package LICENSE/NOTICE, source headers, or package metadata until the required chain-of-title, contributor, historical-distribution, and legal review evidence proves that the grant is valid. Preserve all existing Apache-2.0 and other rights already granted.

**Observed evidence**
- The repository-root `LICENSE` grants MIT rights to project-owned material within its stated scope.
- The Unity package contains a nested proprietary `LICENSE` and `NOTICE`.
- The Unity package's nested LICENSE previously stated that the root LICENSE contained a “project-wide proprietary policy”; that statement was inaccurate and is corrected in this branch.
- Git history records an Apache-2.0 license being added to the Unity package (commit `716b189bdd457aed5f0bd36376a4172fd3983d69`) and a later proprietary replacement (commit `c404ca28ee4a32a601d4ad821ed6fe5c529b0348`).
- The later commit records a rights-holder representation of ownership and authority. That record is not independent chain-of-title proof.

**Required exit evidence**
- File-by-file authorship and contributor/assignment review for the Unity package.
- Documentary support for the rights-holder identity and authority to grant/relicense each included file.
- Review of all Apache-2.0 distributions, recipients, tags, archives, and package-registry copies; preserve rights already granted.
- A qualified legal review deciding and documenting one coherent future license boundary for the Unity package and its relationship to the root MIT license.
- Matching LICENSE, NOTICE, package metadata, source headers, and distribution documentation only after that decision is supported.

**Until closed:** do not claim the whole repository or Unity package is uniformly MIT/open source, uniformly proprietary, or cleared for customer transfer. Do not distribute a paid proprietary Unity package.

## P1 — Establish complete source and binary provenance

**Required exit evidence**
- Identify every contributor and rights holder for source, tests, examples, docs, assets, benchmarks, and generated files included in the exact deliverable.
- Trace `sentience/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so` to reproducible source, compiler/toolchain, build workflow, and commit.
- Confirm whether the binary contains or links third-party code and record each applicable license.
- Produce a file inventory and checksums for the exact release archive.
- Preserve license and attribution files in the package.

**Until closed:** no compiled customer archive is cleared for transfer.

## P1 — Produce resolved dependency inventories

Produce machine-generated SBOMs for each separately distributed deliverable:
- Python runtime and optional extras, including resolved transitive dependencies.
- Native C/C++ build and runtime dependencies.
- Unity managed and native package contents.
- Any customer-specific bundle.

For each SBOM, record tool/version, source lock or build inputs, package versions, license identifiers, unknown-license findings, and review disposition. The current direct-dependency list in `RIGHTS_AUDIT.md` is not a complete SBOM.

**Until closed:** do not make blanket “zero dependency” or fully cleared dependency claims beyond a precisely inspected scope.

## P1 — Define the actual service operation

Before accepting a paid engagement, document:
- Who is the legally authorized contracting and billing operator.
- Applicable business registration, tax, invoicing, and payment requirements.
- Who performs delivery and support, available capacity, and escalation ownership.
- Secure customer intake, access, secret handling, data retention, and deletion process.
- Service catalogue, scope boundaries, change control, acceptance criteria, and realistic support commitments.
- Qualified review of customer terms covering IP, confidentiality, data, warranties, liability, termination, and disputes.

The existing intake checklist, scope template, and pricing policy are planning documents only. They do not establish that a service business, billing system, support team, or customer contract is operational.

## P2 — Build a reproducible customer deliverable

For each proposed service deliverable:
- Pin an exact source commit and supported engine/platform versions.
- Build from a clean environment using documented commands.
- Exclude secrets, development-only files, unapproved samples/assets, and unrelated previews.
- Include the applicable license texts, NOTICE files, SBOM, checksums, and known limitations.
- Run installation/import/build smoke tests on the declared target.
- Record test artifacts and the exact commit tested.
- Compare the final archive contents against the rights/provenance inventory.

## P2 — Validate customer-facing claims

Every claim must map to evidence:
- Unity Editor/Play Mode: owner-reported completion is not independent CI evidence.
- Godot/Unreal: state exact engine version, platform, and level of runtime validation.
- Agent Brain: describe it as middleware around a host-supplied model, not a foundation model.
- NPC Brain: host game retains authority to validate and execute proposed actions.
- AL-MIZAN: evidence assessment, not universal truth verification.
- Performance and scalability: disclose workload, hardware, methodology, and measured results.

## Final go/no-go rule

Commercial readiness is **not closed** until P0 and P1 gates are evidenced for the exact service/deliverable, operational and customer-contract processes are reviewed, and the final package passes reproducible validation. Passing CI alone does not establish ownership, licensing, business authorization, or customer-transfer rights.

No release, customer transfer, payment collection, or public paid offer should be inferred from this register.
