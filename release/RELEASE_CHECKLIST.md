# SENTIENCE v1.5.2 Release Qualification Checklist

A checked item requires reproducible evidence tied to the exact commit and artifact being released. A source file, passing unit test, or portable build is not by itself engine runtime validation.

## Current CI evidence baseline

- Main HEAD: `f4a88f338222b75896f88c523aa60b43e2dbc2a9`.
- Latest inspected main CI: [Run #961](https://github.com/Emadkoso/Npc-brain-/actions/runs/50116556470), overall success; eight executed jobs passed.
- The live GPT acceptance job in run #961 was skipped and must not be counted as passed.
- Open PR #110 is not part of main. Its inspected Spy benchmark, native Windows/Linux, and SENTIENCE CI jobs failed; Unity package and live GPT jobs were skipped. Root cause unresolved.
- Root LICENSE and Python package metadata declare MIT for project-owned material; Unity package has a separate package-level proprietary notice. See [Rights Audit](../docs/RIGHTS_AUDIT.md).

## Documentation synchronization PR #111

Initial CI [run #964](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155581087) and retry attempt 2 of [run #965](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155704928) failed before executing job steps. In the retry, seven SENTIENCE CI jobs and the Spy benchmark reported `runner_id=0` and zero steps; Python 3.9 remained queued at last inspection; live GPT acceptance was skipped. The public GitHub status page listed Actions operational and reported no incident for 2026-12-17. The exact cause remains unresolved; treat this as a runner-startup/assignment failure, not a source-level verdict. A successful run with executed steps is still required.

## Evidence classifications

| Area | Current evidence | Release interpretation |
|---|---|---|
| Python SDK and Agent Brain offline suites | Main CI #961 Python 3.9–3.12 jobs passed | Does not establish live-model quality |
| Python distribution | Wheel build and isolated install passed | Does not prove a public release or commercial rights clearance |
| Release archive | Archive build and isolated install smoke passed | Not a final platform-complete customer artifact |
| C# semantic memory | Lifecycle harness passed | Not Unity Editor/Play Mode acceptance |
| Native C++ / C ABI | Source and consumer tests exist; PR #110 native matrix failed | Native release qualification remains open |
| Unity | Integration source and package present | Exact Editor/Play Mode and target-platform qualification remains open |
| Godot | Community integration source present | Exact platform/runtime qualification remains open |
| Unreal | Community source only | Not runtime-verified |
| Agent Brain live-model evaluation | Live acceptance skipped in main CI #961 | No general capability-improvement claim |
| Rights and provenance | Targeted audit incomplete | Blocking for any proprietary commercial artifact |

## Release gates

### Distribution and metadata
- [ ] Rebuild wheel and SDK packages from the exact release candidate commit.
- [ ] Inspect archive contents and verify platform-specific binaries.
- [ ] Generate SHA-256 checksums and a versioned software bill of materials.
- [ ] Reconcile package metadata, root LICENSE, NOTICE, manifests, README, and release notes.
- [ ] Test the exact artifact in a clean environment.
- [ ] Create a tag/release only after all blocking gates pass.

### Rights and provenance
- [ ] Complete file-by-file authorship, contributor, and license review, including historical and third-party notices.
- [ ] Verify provenance and third-party contents of the bundled Linux x86_64 native library.
- [ ] Confirm every component in any proprietary deliverable may lawfully be distributed in the intended form.
- [ ] Review every dependency and notice in the exact archive.
- [ ] Obtain qualified legal review of customer-facing terms before use.
- [ ] Preserve historical and third-party license grants.

### Unity and other engine integrations
- [ ] Run the exact Unity package in the declared Unity Editor version.
- [ ] Pass Edit Mode and Play Mode tests on every advertised platform.
- [ ] Test existing-NPC integration, action feedback, cancellation, late/duplicate feedback, shutdown, native-library absence, and fallback.
- [ ] Qualify Godot and Unreal separately before advertising runtime support.

### Agent Brain
- [ ] Run preregistered held-out paired live-model evaluation against the same raw model.
- [ ] Record task-level outcomes, confidence intervals, latency, provider-reported token/cost usage, failures, and exclusions.
- [ ] Complete adversarial security, authorization, persistence recovery, approval, and provider-failure tests.
- [ ] Keep Agent Brain in preview until its gates pass.

### Customer and commercial operations
- [ ] Validate the offer with supervised design-partner evaluations.
- [ ] Define support, update, renewal, refund, tax, invoicing, and incident processes.
- [ ] Verify pricing and customer willingness to pay.
- [ ] Do not advertise checkout, automated license delivery, or a support SLA until implemented.

## Current decision

**Not release-cleared for paid production distribution.** Main CI #961 is a positive automated validation result for its executed jobs, but rights/provenance, native cross-platform qualification, engine runtime acceptance, and live Agent Brain evaluation remain open.
