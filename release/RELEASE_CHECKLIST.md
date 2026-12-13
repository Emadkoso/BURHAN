# SENTIENCE 1.5.1-rc.1 Release Candidate Checklist

A checked item must have reproducible evidence. Source presence alone is not runtime validation.

## Confirmed on the merged main baseline

- [x] Apache-2.0 license metadata, root LICENSE/NOTICE, and Unity package notices are present.
- [x] NPC coordinate regression fixed in PR #26; full CI passed 8/8 on the PR (run 49094218334).
- [x] TII persistent collections bounded by `memory_limit`; memory limit survives snapshots; TII constructor preserves its persistence path; Agent Brain turn IDs remain monotonic across eviction/restart. PR #27; CI passed 8/8 (run 49094668147).
- [x] Agent approval history and daily-cost diagnostics bounded; pending/executing approvals are preserved and the runtime fails closed when the history cap is saturated. PR #28; CI passed 8/8 (run 49094923421).
- [x] Latest merged-main CI completed successfully: 8/8 jobs, including Python 3.9–3.12, native ASan/LSan, portable .NET/Unity core, wheel/sdist build, release archive smoke, and TestPyPI baseline install (run 49095032427).
- [x] Python 3.12 suite reported 120 passing tests in CI run 49094923421.
- [x] TestPyPI install verification for the previously published `sentience-npc==1.5.0` passed in merged-main CI. This does not mean the current release candidate has been uploaded.

## Release-candidate validation still required

- [x] Run the complete CI matrix on the exact RC branch and merged main: PR run 49095490585 and main run 49095605172 both passed 8/8 jobs.
- [x] Build source archive, wheel, and sdist from the merged RC commit; archive installation passed and the distribution artifact (including SHA-256SUMS) is retained as artifact 16668456740.
- [ ] Publish `1.5.1-rc.1` to TestPyPI using Trusted Publishing, then install it in a clean environment and run import/API smoke tests.
- [ ] Reproduce Unity Editor compilation and Play Mode with an existing NPC, and attach logs. A previous Unity integration success was user-reported, but no reproducible Editor/Play Mode artifact is attached here.
- [x] Keep Unreal and Godot classified as community-maintained, source-only, and not runtime-verified.
- [ ] Run a broader paired live-model Agent Brain evaluation. Existing live evidence covers only two scenarios and three repetitions; it is not a general reasoning or competitor-superiority proof.
- [ ] Review third-party notices and verify the final archive excludes generated build/cache files.
- [ ] After all RC gates pass, create the immutable tag `v1.5.1-rc.1` and GitHub Release with artifacts, checksums, release notes, and the final compatibility statement.

## Release truth

- Target candidate: **1.5.1-rc.1**
- License: **Apache-2.0**
- Status: **release-candidate validation; not published**
- NPC Brain: deterministic offline NPC decision runtime; Unity Editor/Play Mode reproduction remains a release gate.
- Agent Brain: development preview; external model required; not production-certified.
- Unreal/Godot: source-only, no runtime verification.
- TestPyPI: version 1.5.0 previously published and install-verified; candidate 1.5.1-rc.1 not yet published.
- Final tag / GitHub Release: **not created**

Do not set `publish_ready` to true or describe this candidate as published until the blocking evidence above is attached to the exact RC commit.
