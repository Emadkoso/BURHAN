# SENTIENCE Rights and Distribution Audit

**Audit date:** 2026-12-17  
**Scope:** targeted verification of the root license, Python package metadata, Unity package notices, and documented release constraints on the current `main` tree.  
**Status:** INCOMPLETE — no commercial customer archive has been qualified. The current repository contains materially different licensing signals; full chain-of-title, binary provenance, dependency, and historical-distribution review remains outstanding.

## 1. Intended product model

The intended model for future, rights-cleared commercial deliveries is proprietary and closed-source, with compiled deliverables supplied under a separately reviewed commercial agreement.

This intended model is not the same as the licensing status of the current public repository or previously published releases. A future proprietary delivery must be assembled from components whose rights basis permits that delivery. Existing grants and third-party terms must be honored.

## 2. Verified licensing signals

The following files were read directly from the current `main` branch:

- Root `LICENSE`: contains the standard MIT License grant and states that it applies to project-owned material, while third-party components remain under their own terms.
- Root `pyproject.toml`: declares `license = {text = "MIT"}` and the classifier `License :: OSI Approved :: MIT License`.
- `sentience/bridges/unity/SentienceCognitiveAI/LICENSE`: contains a proprietary notice for the Unity package, limits new distributions to a separate written agreement, and expressly preserves rights in copies previously received under Apache License 2.0.
- `sentience/bridges/unity/SentienceCognitiveAI/package.json`: declares `"license": "SEE LICENSE IN LICENSE"`.
- `sentience/bridges/unity/SentienceCognitiveAI/NOTICE`: identifies the product identity and states that third-party components retain their own terms.

**Important discrepancy:** the root MIT license and Python package metadata do not match a claim that the whole repository or Python distribution is currently proprietary. The Unity package has a separate proprietary notice, but the interaction between that package-level notice, the root MIT grant, historical Apache-2.0 headers, public source availability, and prior distributions must be reviewed before commercial distribution. Do not change or remove existing license notices as a shortcut.

## 3. Rights-holder representation and limits

A project-owner representation has been recorded that the Unity package is intended to be distributed under a proprietary model. That representation is not an independent chain-of-title investigation, does not establish ownership of every file, and is not a legal opinion.

Before any paid customer delivery, document authorship or assignment for each included source file, asset, documentation item, benchmark, and historical contribution. Preserve any rights already granted to recipients.

## 4. Remaining rights and provenance work

- Confirm authorship and assignment/ownership for every source file, Unity asset, documentation file, benchmark, and historical contribution included in the exact commercial package.
- Reconcile the root MIT grant and Python package metadata with the proposed commercial product boundary. Do not represent the current Python package or repository as closed-source.
- Review all historical Apache-2.0, MIT, and file-level notices individually; do not assume a later proprietary notice revokes earlier grants.
- Verify provenance and licensing for the bundled native binary `Plugins/x86_64/libsentience_core.so`, including whether it is built solely from SENTIENCE-owned source and whether embedded third-party components are present.
- Produce a dependency inventory/SBOM for Python, native C++, Unity, and all release artifacts.
- Review every dependency and third-party notice in the exact distribution archive.
- Inspect release assets, package registry uploads, and distribution records before making claims about the rights applicable to any delivered component.
- Obtain qualified legal review of the customer-facing commercial agreement before signing or selling.

## 5. Technical packaging constraints

The current Unity package manifest targets Unity 2021.3. The documented NavMesh sample is a focused grid-aligned top-down example, not a universal adapter. The documented bundled native library is Linux x86_64 only.

The exact customer deliverable must be inspected before release. In particular:

- A Unity package containing C# source files is not a compiled-only deliverable.
- A compiled-only Unity distribution requires a verified build pipeline that produces the required managed assemblies and native binaries for the declared target platforms.
- Do not include repository tests, development-only files, unapproved assets, secrets, or unrelated Agent Brain preview material.
- Do not claim platform compatibility beyond the binaries and Unity versions actually built and tested.
- Perform a clean-machine import and end-to-end Play Mode acceptance run using the exact candidate archive.

## 6. Release rule

No new proprietary commercial release or paid production deployment should be announced until every included component has a documented rights basis, the exact archive has been inspected, dependencies permit the planned compiled distribution, and the customer agreement has received qualified legal review.

A limited design-partner evaluation is a separate activity and still requires a reviewed scope, rights-cleared evaluation materials, and appropriate supervision. Do not describe the current public repository as confidential or as a trade secret.

## 7. CI investigation

Workflow run [#281](https://github.com/Emadkoso/Npc-brain-/actions/runs/49182780797) and its retry both marked all executable jobs failed within approximately two seconds, with `runner_id=0` and zero steps recorded. The semantic-memory holdout job was skipped. This is not evidence of a source-code test failure because no runner executed the workflow steps. The retry did not resolve the infrastructure/startup failure. Check repository Actions enablement and the account's Actions minutes/billing or runner availability before another retry; do not interpret this as a passing or failing code test.
