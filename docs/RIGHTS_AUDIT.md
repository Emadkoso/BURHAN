# SENTIENCE Rights and Distribution Audit

**Audit date:** 2026-12-14  
**Scope:** preliminary repository-tree and license-metadata review of the current `main` tree.  
**Status:** INCOMPLETE — do not describe the complete product or Unity package as fully rights-cleared or exclusively proprietary yet.

## 1. Intended product model

The intended model for new, rights-cleared SENTIENCE releases is fully proprietary and closed-source. Customer deliveries are intended to contain compiled deliverables only under a signed commercial agreement.

The root `LICENSE` and `NOTICE` expressly limit the proprietary notice to material for which the Licensor holds the necessary rights. Third-party, contributor, historical, and file-level terms are not overridden.

## 2. Confirmed repository findings

### Unity package has an explicit Apache-2.0 license declaration

The following current-main files expressly identify the Unity package as Apache-2.0:

- `sentience/bridges/unity/SentienceCognitiveAI/LICENSE` — contains the Apache License, Version 2.0 text.
- `sentience/bridges/unity/SentienceCognitiveAI/package.json` — declares `"license": "Apache-2.0"`.
- `sentience/bridges/unity/SentienceCognitiveAI/NOTICE` — states that the product includes software licensed under Apache-2.0 and identifies the copyright line as `ENTITY 8 / SENTIENCE Research`.
- `sentience/bridges/unity/SentienceCognitiveAI/Runtime/Core/NPCBrain.cs` — header states: `Copyright (c) 2026 ENTITY 8 / SENTIENCE Research. Licensed under the Apache License, Version 2.0.`

**Disposition:** this package is not currently represented as exclusively proprietary by its own package metadata and file-level notices. It is excluded from any claim that the whole product has already been converted to closed-source. Do not delete or replace its Apache license files, notices, or headers until the rights holder and authority to relicense are confirmed. If the rights holder authorizes proprietary relicensing for new versions, update the package license, notice, and relevant file headers together and retain a record of the authorization. Otherwise, exclude or replace the package in a proprietary distribution.

### Root-level proprietary notice

The root `LICENSE` is now a proprietary policy notice for SENTIENCE-owned material only. It does not erase any independent file-level or third-party license. This qualification is intentional and must remain.

### Python package metadata

`pyproject.toml` now declares `LicenseRef-SENTIENCE-Proprietary` and a proprietary classifier. This metadata does not itself establish ownership of every Python source file or dependency. The release artifact still requires a provenance and dependency audit.

## 3. Required audit work not yet completed

- Confirm the legal identity and rights chain for `Emad Koso` and `ENTITY 8 / SENTIENCE Research`, including whether the same rights holder controls both names.
- Confirm authorship and assignment/ownership of all source files, Unity assets, documentation, benchmarks, and historical contributions.
- Review every source-file header and historical license declaration across the complete repository, not only the files listed above.
- Produce a dependency inventory/SBOM for Python, native C++, Unity, and all release artifacts.
- Identify and exclude or replace components whose license or ownership does not permit the intended proprietary distribution.
- Inspect historical tags, release assets, package registry uploads, and any prior copies before making claims about what rights were granted to recipients.
- Obtain qualified legal review of the customer-facing commercial agreement before signing or selling.

## 4. Release rule

A release may be described as fully proprietary and closed-source only after every included component has a documented rights basis and every dependency's license permits the planned compiled distribution. If any component remains under Apache-2.0 or another independent license, describe that component accurately and comply with its terms or exclude it.

## 5. CI investigation

Workflow run [#281](https://github.com/Emadkoso/Npc-brain-/actions/runs/49182780797) and its retry both marked all executable jobs failed within approximately two seconds, with `runner_id=0` and zero steps recorded. The semantic-memory holdout job was skipped. This is not evidence of a source-code test failure because no runner executed the workflow steps. The retry did not resolve the infrastructure/startup failure. Check repository Actions enablement and the account's Actions minutes/billing or runner availability before another retry; do not interpret this as a passing or failing code test.
