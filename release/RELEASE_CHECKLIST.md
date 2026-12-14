# SENTIENCE 1.5.1-rc.1 Release Candidate Checklist

A checked item must have reproducible evidence tied to the exact commit being released. A source file or a successful portable build is not engine runtime validation.

## Current CI evidence baseline

- Recorded CI evidence: [Run #304](https://github.com/Emadkoso/Npc-brain-/actions/runs/49272877374), on commit `2129787d251dd5e860163ebe6938a96dbe582aca`, completed with overall conclusion **success**.
- Successful jobs: Python 3.9, 3.10, 3.11, and 3.12; Python distribution build; release archive install smoke; and portable .NET Standard 2.1 C# core checks.
- The `semantic-memory-holdout` job was **skipped** in run #304. It is not a passing result. A separate diagnostic ran successfully on PR #49 (run #267), but its report is not blind and `release_gate_passed=false`.
- Unity Editor/Play Mode remains unverified.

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
| Commercial rights provenance | Unity package source metadata aligned after rights-holder confirmation; full repo/binary/dependency audit pending | Blocking for a fully cleared closed-source distribution |

## Release-candidate gates

### Distribution and metadata
- [ ] Rebuild wheel and compiled SDK packages from the exact release candidate commit.
- [ ] Inspect archive contents; exclude generated build/cache artifacts and SENTIENCE source files.
- [ ] Generate SHA-256 checksums and a software bill of materials.
- [ ] Verify package metadata, root LICENSE, NOTICE, manifest, README, and release notes agree.
- [ ] Test compiled deliverables in a clean environment.
- [ ] Create a tag and release only after all blocking gates pass.

### Proprietary licensing and provenance
- [ ] Complete file-by-file copyright, contributor, and license-header review, including historical Apache-2.0, AGPL-3.0, and legacy notices.
- [x] Record the rights holder's explicit confirmation of ownership/control of ENTITY 8 / SENTIENCE Research and authority to designate new Unity package distributions as proprietary; align package LICENSE, NOTICE, package.json, and all 19 C# source headers. Prior Apache-2.0 grants, if any, remain unaffected.
- [ ] Verify provenance and third-party contents of the bundled Unity native binary (`Plugins/x86_64/libsentience_core.so`) before including it in a proprietary release.
- [ ] Review every dependency and third-party notice in the exact distribution archive.
- [ ] Confirm every component in the closed-source build is owned by the Licensor or can lawfully be distributed in compiled form under its applicable license.
- [ ] Exclude, replace, or separately comply with any component that cannot be included in the proprietary distribution.
- [ ] Obtain qualified legal review of the proprietary customer agreement and customer-facing license workflow.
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
