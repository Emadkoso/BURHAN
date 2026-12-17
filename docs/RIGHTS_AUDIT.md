# SENTIENCE Rights and Distribution Audit

**Audit date:** 2026-12-18  
**Scope:** targeted review of root license, Python package metadata, Unity package notices, repository visibility, and release constraints.  
**Status:** INCOMPLETE — no commercial customer archive has been qualified. This is not a legal opinion or a complete chain-of-title investigation.

## 1. Intended future product model

The intended strategy for future, rights-cleared commercial deliveries may use compiled deliverables and separately reviewed written commercial terms. This intent does not change the current license of the repository, Python package, historical copies, or third-party components.

## 2. Verified current licensing signals

The following files were inspected on the current main tree:

- Root `LICENSE`: standard MIT License for project-owned material, with third-party components remaining under their own terms.
- Root `pyproject.toml`: declares MIT licensing metadata for the Python distribution.
- `sentience/bridges/unity/SentienceCognitiveAI/LICENSE`: separate proprietary notice for the Unity package, with qualifications preserving historical Apache License 2.0 rights where previously granted.
- Unity `package.json`: points to the package-local LICENSE.
- Unity `NOTICE`: retains third-party notice boundaries.

**Current conclusion:** the root project and Python package must not be described as wholly proprietary. The Unity package's separate notice does not automatically establish rights over every file, binary, dependency, or historical contribution in the repository.

## 3. Repository visibility

The repository is currently **public**. Visibility is an access-control setting; it does not change copyright ownership, license grants already made, third-party obligations, or the rights applicable to historical distributions.

Do not use repository privacy as evidence that all material is proprietary or that previous open-source grants have been revoked.

## 4. Rights and provenance work still open

- Complete a file-by-file review of authorship, assignment, contributor rights, and license headers for the exact proposed distribution.
- Reconcile root MIT terms, package-local Unity notice, historical Apache-2.0 and other file-level notices, and prior recipient copies.
- Verify provenance and embedded third-party components in `sentience/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so`.
- Generate a versioned SBOM covering Python, native C++, Unity, Godot/Unreal community materials where distributed, and all selected extras.
- Review every dependency and third-party notice in the exact release archive.
- Inspect package registry uploads, external release assets, and historical distribution records.
- Obtain qualified legal review of any customer-facing commercial agreement before use.

## 5. Packaging constraints

The Unity package contains C# source and a bundled Linux x86_64 native library. A source-containing package is not a compiled-only deliverable. Do not claim Windows/macOS Unity support based only on source metadata or workflow intent.

Before a customer release:
- Build the exact candidate for each declared target.
- Inspect the archive and its native/managed binaries.
- Verify third-party license compliance and source-exclusion requirements.
- Perform clean-machine import, Editor, and Play Mode acceptance.
- Publish checksums and an SBOM for the exact artifact.

## 6. Release rule

Do not announce a proprietary commercial release or paid production deployment until every included component has a documented rights basis, the exact artifact is inspected, dependencies permit the intended distribution, and the customer agreement has received qualified legal review.

## 7. Latest CI and workflow evidence

Main [CI run #968](https://github.com/Emadkoso/Npc-brain-/actions/runs/50159547606), attempt 2, on commit `58472eb84d92f772373a1c30055d22475f56ab60`, completed successfully: all eight executable jobs passed. The live GPT acceptance job was skipped. This is software-test evidence only and does not change the incomplete rights/provenance status. This is software CI evidence, not a rights audit or release qualification.

Open [PR #110](https://github.com/Emadkoso/Npc-brain-/pull/110) proposes native cross-platform workflow changes and is not merged. Its inspected Spy benchmark, Windows/Linux native, and SENTIENCE CI jobs failed; the Unity package and live GPT jobs were skipped. The root cause is unresolved because the retrieved job logs were unavailable. Do not attribute those failures to repository privacy or a specific code defect without further evidence.

The earlier CI #281 runner-startup incident remains historical. The latest main run #968 shows that GitHub Actions executed successfully on the private repository; this does not explain PR #110 failures.


## 8. Documentation synchronization CI note

PR #111's initial CI [run #964](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155581087) failed before any job steps ran. Retry attempt 2 of [run #965](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155704928) reproduced this: seven SENTIENCE CI jobs and the Spy benchmark failed with `runner_id=0` and zero steps; one Python job was still queued at last inspection; live GPT acceptance was skipped. The public GitHub status page showed Actions operational with no incident reported for 2026-12-18. The precise cause is therefore unresolved; do not claim a confirmed GitHub-wide outage or a code defect. These CI events do not alter the incomplete rights/provenance status above.