# SENTIENCE Release and Distribution Checklist

A checked item must have reproducible evidence tied to the exact commit and artifact being released. A source file, portable build, or successful CI workflow is not engine runtime validation or commercial rights clearance.

## Current baseline

- Main HEAD reviewed for this checklist: `58472eb84d92f772373a1c30055d22475f56ab60`.
- Main CI [#968](https://github.com/Emadkoso/Npc-brain-/actions/runs/50159547606) completed with eight executable jobs successful; live GPT acceptance was skipped.
- The adopted business model is **open source + paid services**. This checklist does not authorize a proprietary software-license sale or exclusive rights over MIT-covered code.
- Root MIT and Python package metadata do not establish uniform licensing for every repository component. The Unity package carries a separate proprietary notice; see [Rights Audit](../docs/RIGHTS_AUDIT.md).
- Current release manifest has `publish_ready: false`.

## Evidence classifications

| Area | Current evidence | Release interpretation |
|---|---|---|
| Python SDK and package | Python 3.9–3.12 matrix, distribution build and isolated install checks in main CI #968 | CI-tested for named checks; not every environment |
| Native C++ core / C ABI | Native consumer and lifecycle tests | Attach exact target-platform build/test evidence |
| Portable C# core | C# semantic-memory lifecycle job in main CI #968 | Not Unity Editor or Play Mode acceptance |
| Unity integration | Runtime bridge exists; owner reports Editor/Play Mode issues resolved | Independent logs/artifacts and built-player target qualification are not recorded in the current release evidence |
| Godot integration | Community 2D bridge and extension source exist | Release-specific version/platform runtime evidence required |
| Unreal | Community source only | Do not claim runtime support |
| Agent Brain | Offline runtime contracts and benchmark tooling | Development preview; no broad held-out live-model uplift established |
| Live-model evaluation | Live GPT CI acceptance was skipped | Not evidence of live-model improvement |
| Rights and provenance | Root MIT/Python MIT; separate Unity proprietary notice; incomplete full audit | Distribution boundary remains unresolved for Unity package and bundled binary |

## Gate A — source and license consistency

- [ ] Confirm the exact source commit, version, and release tag.
- [ ] Verify root README, NOTICE, package metadata, release manifest, rights audit, and release notes describe the same business model.
- [ ] Preserve all existing license grants and third-party notices.
- [ ] Complete file-level authorship, contributor, and chain-of-title review for the exact distributed files.
- [ ] Resolve the Unity package's separate proprietary notice against root MIT and historical grants with qualified legal review.
- [ ] Verify provenance and third-party contents of the bundled Unity native binary.
- [ ] Produce an SBOM/dependency inventory for each actual distribution.
- [ ] Inspect exact archive contents and checksums.
- [ ] Scan current files and repository history for accidentally committed credentials; a default-branch scan alone is not a history audit.

## Gate B — technical release qualification

- [ ] Run the full required CI suite on the exact release candidate.
- [ ] Record each job as passed, failed, or skipped; do not count skipped jobs as passes.
- [ ] Build and test the exact native targets and architectures being advertised.
- [ ] Run the Unity project in the declared Editor version and retain Editor, Edit Mode, and Play Mode logs.
- [ ] Test the exact Unity package in a clean project and a built player for every advertised platform.
- [ ] Run Godot tests only for the exact versions/platforms being claimed.
- [ ] Do not advertise Unreal runtime support without UBT/UHT and runtime evidence.
- [ ] Record performance with workload, hardware, engine version, seeds, and methodology.

## Gate C — public open-source release

- [ ] Verify all project-owned files in the release have a documented license basis.
- [ ] Include applicable license and third-party notices.
- [ ] Build source and binary artifacts reproducibly where applicable.
- [ ] Generate SHA-256 checksums and release notes.
- [ ] Verify installation from the exact published artifact in a clean environment.
- [ ] Ensure the release does not imply exclusive ownership of MIT-covered code.
- [ ] Publish only after the release owner approves the evidence.

## Gate D — paid services readiness

- [ ] Define each service's scope, deliverables, exclusions, acceptance criteria, and support boundary.
- [ ] Confirm a legally authorized adult/business operator is responsible for contracting, invoicing, taxes, and customer obligations.
- [ ] Obtain qualified legal review of the service agreement, IP clauses, confidentiality, liability, and payment terms.
- [ ] Verify the rights basis for every customer-specific deliverable and third-party component.
- [ ] Establish support capacity, response expectations, and an operational process before offering an SLA.
- [ ] Validate demand and pricing through customer discovery; internal planning ranges are not public prices.
- [ ] Do not claim services are available, accept payment, or promise delivery until the business and legal gates are actually met.

## Existing releases

- `v1.5.2` is published as a GitHub release without attached binary assets.
- `v1.0.1` has a historical ZIP asset. Its existence is not proof that its contents, provenance, or rights are cleared under the current model.
- Preserve historical artifacts and applicable recipient rights. Do not silently relabel or delete previously distributed artifacts as a substitute for rights review.

## Current decision

- Release manifest: `publish_ready: false`.
- Full rights/provenance audit: incomplete.
- Unity package licensing boundary: unresolved.
- Paid services operation: not established.
- No proprietary software sale or paid production distribution is authorized by this checklist.

A release may be marked ready only after the applicable gates above are supported by evidence for the exact artifact and reviewed by the responsible, legally authorized operator.
