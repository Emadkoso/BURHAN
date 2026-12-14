# SENTIENCE 1.5.1-rc.1 Release Candidate Checklist

A checked item must have reproducible evidence tied to the exact commit being released. A source file or a successful portable build is not engine runtime validation.

## Current repository and CI baseline

- Current main baseline at the time of this checklist correction: `34fe63e7426c45a732a274a5807475fadb0b8ca2`.
- Recorded CI evidence: [Run #239](https://github.com/Emadkoso/Npc-brain-/actions/runs/49159843601), on commit `21535e6d0642ba944047662a4d4955c1d5b88a80`, completed with overall conclusion **success**.
- Successful jobs in run #239: Python 3.9, 3.10, 3.11, and 3.12; Python distribution build; release archive install smoke; and portable .NET Standard 2.1 C# core checks.
- The `semantic-memory-holdout` job was **skipped**. It is not a passing result.
- The later main commits correcting archived licensing documentation did not change the CI evidence above; do not describe run #239 as having tested those later commits.

## Evidence classifications

| Area | Current classification | Release interpretation |
|---|---|---|
| Python SDK and package build | CI tested in run #239 | Does not prove current candidate was published |
| Native C++ core / C ABI | Separate native test process exists | Attach exact release-commit logs and sanitizer results |
| Portable C# core | CI tested in run #239 | Not Unity Editor or Play Mode verification |
| Unity Editor / Play Mode | Pending | Blocking for a production Unity integration claim |
| Unreal / Godot | Community source-only; not runtime-verified | Do not claim official support |
| Agent Brain | Development preview | External model required; not production-certified |
| Live-model evaluation | Small historical pilot only | Not broad evidence of improvement or superiority |
| Commercial rights provenance | File-by-file audit pending | Blocking for a fully cleared closed-source commercial distribution |

## Release-candidate gates

### Distribution and metadata
- [ ] Rebuild wheel and source archive from the exact release candidate commit.
- [ ] Inspect archive contents; exclude generated build/cache artifacts.
- [ ] Generate SHA-256 checksums and a software bill of materials.
- [ ] Verify package metadata, root LICENSE, NOTICE, manifest, README, and release notes agree.
- [ ] Publish the candidate to TestPyPI using the configured trusted workflow, then install it in a clean environment and run import/API smoke tests.
- [ ] Create a tag and release only after all blocking gates pass.

### Proprietary licensing and provenance
- [ ] Complete file-by-file copyright, contributor, and license-header review, including historical Apache-2.0, AGPL-3.0, and legacy notices.
- [ ] Review every dependency and third-party notice in the exact distribution archive.
- [ ] Confirm that every component in the closed-source build is owned by the Licensor or can lawfully be distributed in compiled form under its applicable license.
- [ ] Exclude, replace, or separately comply with any component that cannot be included in the proprietary distribution.
- [ ] Obtain qualified legal review of the proprietary customer agreement, privacy/security terms, and customer-facing license workflow.
- [ ] Verify that the release archive contains no SENTIENCE source files unless a separately signed source-access agreement authorizes them.

### Unity integration
- [ ] Run the project in the actual Unity Editor on the declared Unity version.
- [ ] Pass Edit Mode and Play Mode tests with attached logs.
- [ ] Validate an existing NPC, action execution feedback, cancellation, duplicate/late feedback, shutdown, missing native library, and fallback to the original controller.
- [ ] Record reproducible latency, memory, and workload measurements.

### Agent Brain
- [ ] Run a preregistered held-out paired evaluation against the same base model without middleware.
- [ ] Report task categories, sample size, repetitions, failure cases, latency, token/cost overhead, and uncertainty.
- [ ] Validate tool allowlists, human approvals, persistence recovery, budgets, audit records, and provider failure handling.
- [ ] Keep the component labeled development preview until the acceptance criteria are met.

## Release truth

- Candidate version: **1.5.1-rc.1**.
- Project-level policy: **proprietary / closed-source for rights-cleared SENTIENCE-owned components**, subject to file-level rights and third-party audit.
- Release status: **candidate validation; not a stable published release**.
- `publish_ready`: **false**.
- Unity: official target; Editor/Play Mode verification pending.
- Agent Brain: development preview; external model required; not production-certified.
- Unreal/Godot: community source-only; no runtime verification.
- No claim of commercial production readiness is supported until the applicable gates above are evidenced.
