# SENTIENCE Rights and Distribution Audit

**Audit date:** 2026-12-14  
**Scope:** preliminary repository-tree and license-metadata review of the current `main` tree.  
**Status:** INCOMPLETE — Unity package relicensing metadata has been aligned following the rights holder's explicit confirmation, but the complete repository, binary provenance, dependencies, and release artifacts still require review.

## 1. Intended product model

The intended model for new, rights-cleared SENTIENCE releases is fully proprietary and closed-source. Customer deliveries are intended to contain compiled deliverables only under a signed commercial agreement.

The root `LICENSE` and package-level notices apply only to material for which the Licensor holds the necessary rights. Third-party, contributor, historical, and independent file-level terms are not overridden.

## 2. Rights-holder confirmation and Unity package disposition

The repository owner explicitly confirmed in this conversation that **ENTITY 8 / SENTIENCE Research and the Unity package rights belong to them in full**, and that they have authority to designate the package's new distributions as proprietary.

Based on that confirmation, the current `main` update aligns the Unity package's own licensing metadata and source headers with the proprietary policy:

- `sentience/bridges/unity/SentienceCognitiveAI/LICENSE` — replaced the Apache-2.0 license text with a package-level proprietary notice.
- `sentience/bridges/unity/SentienceCognitiveAI/package.json` — changed the package license field to `SEE LICENSE IN LICENSE`.
- `sentience/bridges/unity/SentienceCognitiveAI/NOTICE` — now identifies the proprietary rights holder and preserves the historical-copy qualification.
- All 20 C# source files in the reviewed Unity package tree — verified to carry the proprietary copyright/license header.

The confirmation is a rights-holder representation recorded for project administration; it is not an independent chain-of-title investigation or legal opinion. Any copies previously received under Apache License 2.0 remain governed by the terms applicable to those copies. The new proprietary designation does not retroactively revoke previously granted rights.

## 3. Remaining rights and provenance work

- Confirm authorship and assignment/ownership for every source file, Unity asset, documentation file, benchmark, and historical contribution across the complete repository.
- Verify provenance and licensing for the bundled native binary `Plugins/x86_64/libsentience_core.so`, including whether it is built solely from SENTIENCE-owned source and whether any embedded third-party components are present.
- Produce a dependency inventory/SBOM for Python, native C++, Unity, and all release artifacts.
- Review every dependency and third-party notice in the exact distribution archive.
- Inspect historical tags, release assets, package registry uploads, and any prior copies before making claims about what rights were granted to recipients.
- Obtain qualified legal review of the customer-facing commercial agreement before signing or selling.

## 4. Root-level proprietary notice and Python metadata

The root `LICENSE` is a proprietary policy notice for SENTIENCE-owned material only. It does not erase any independent third-party or historical license. This qualification is intentional and must remain.

`pyproject.toml` declares `LicenseRef-SENTIENCE-Proprietary` and a proprietary classifier. This metadata does not itself establish ownership of every Python source file or dependency. The release artifact still requires a provenance and dependency audit.

## 5. Release rule

A release may be described as fully proprietary and closed-source only after every included component has a documented rights basis and every dependency's license permits the planned compiled distribution. If any component remains under an independent license, describe that component accurately and comply with its terms or exclude it.

## 6. CI investigation

Workflow run [#281](https://github.com/Emadkoso/Npc-brain-/actions/runs/49182780797) and its retry both marked all executable jobs failed within approximately two seconds, with `runner_id=0` and zero steps recorded. The semantic-memory holdout job was skipped. This is not evidence of a source-code test failure because no runner executed the workflow steps. The retry did not resolve the infrastructure/startup failure. Check repository Actions enablement and the account's Actions minutes/billing or runner availability before another retry; do not interpret this as a passing or failing code test.
