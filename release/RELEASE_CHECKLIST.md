# SENTIENCE 1.5.1-rc.1 Release Candidate Checklist

A checked item must have reproducible evidence tied to the exact commit being released. A source file or a successful portable build is not engine runtime validation.

## Current CI evidence baseline

- Latest main-branch evidence: [Run #308](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274804975), on commit `a4274113c888efc07cb2051e66060edf1db771fd`, completed with overall conclusion **success** and 8 active jobs.
- Latest PR #50 evidence: [Run #307](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274639830), on current head `763fd93f93e65903b4f268f15464c68845b49073`, completed with all 9 jobs successful, including the Wilcoxon fallback regression test.
- The semantic-memory diagnostic in PR #50 run #307 reported `passed=true` and `semantic_answerability_gate_passed=true`, but `release_gate_passed=false`; the dataset is explicitly previously inspected, not a blind holdout. The semantic-memory job was skipped in main run #308.
- The project owner confirms actual SENTIENCE runtime operation inside both Unity and Godot. This owner-confirmed integration status is distinct from PR #49's automated EditMode source tests and from independent release-target qualification.
- PR #49's current head has no GitHub Actions run recorded in this review. Exact Unity/Godot versions, reproducible runtime logs, and target-platform evidence should be attached to the release evidence bundle.

## Evidence classifications

| Area | Current classification | Release interpretation |
|---|---|---|
| Python SDK and package build | Main CI #308 and PR #50 CI #307 | Does not prove current candidate was published |
| Native C++ core / C ABI | Separate native test process exists | Attach exact release-commit logs and sanitizer results |
| Portable C# core | Main CI #308 and PR #50 CI #307 | Not Unity Editor or Play Mode verification |
| Unity integration | Runtime operation owner-confirmed; exact versioned release evidence still to be attached | Release-target qualification remains required |
| Godot integration | Runtime operation owner-confirmed; exact versioned release evidence still to be attached | Release-target qualification remains required |
| Unreal | Community source-only; not runtime-verified | Do not claim runtime support |
| Agent Brain | Development preview | External model required; not production-certified |
| Live-model evaluation | CLI validation and scripted offline probe; no current live paired run | Not evidence of improvement or superiority |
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

### Unity and Godot integration
- [x] Record that the project owner confirms actual runtime operation of SENTIENCE inside Unity and Godot; this establishes integration status, not universal compatibility.
- [ ] Attach exact Unity and Godot versions, target platforms, build configurations, and reproducible runtime logs for the release targets.
- [ ] Run release-candidate-specific regression checks for the declared Unity and Godot targets. PR #49 contains Unity lifecycle regression test source, but its current head has no recorded GitHub Actions run in this review.
- [ ] Pass Edit Mode and Play Mode tests with attached logs.
- [ ] Validate an existing NPC, action execution feedback, cancellation, duplicate/late feedback, shutdown, missing native library, and fallback to the original controller.
- [ ] Record reproducible latency, memory, and workload measurements in the real engine. The current synthetic 200-NPC smoke check reports about 23.25 group simulation ticks/second; it is not rendered Unity FPS.

### Agent Brain
- [ ] Run a preregistered held-out paired evaluation against the same base model without middleware. The current paired benchmark utility requires `OPENAI_API_KEY` and a configured model/provider endpoint; CI currently validates its CLI but does not run the live comparison.
- [ ] Report task categories, sample size, repetitions, failure cases, latency, token/cost overhead, and uncertainty.
- [ ] Validate tool allowlists, human approvals, persistence recovery, budgets, audit records, and provider failure handling.
- [ ] Keep the component labeled development preview until the acceptance criteria are met.

## Release truth

- Candidate version: **1.5.1-rc.1**.
- Project-level policy: **proprietary / closed-source for rights-cleared SENTIENCE-owned components**, subject to file-level rights and third-party audit.
- Release status: **candidate validation; not a stable published release**.
- `publish_ready`: **false**.
- Unity and Godot: runtime operation confirmed by the project owner; exact release-target evidence and version matrix remain to be attached.
- Agent Brain: development preview; external model required; not production-certified.
- Unreal: community source-only; no runtime verification.
- No claim of commercial production readiness is supported until the applicable gates above are evidenced.
