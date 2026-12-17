# Pull Request Backlog Archive

This register records deferred, superseded, and subsequently resolved pull requests from the backlog cleanup on 2026-12-18. Closing a PR is an administrative decision only: it does not merge, delete, or rewrite its head branch or commits. Branches and head SHAs below are retained as recovery references. Reopening remains possible.

## Deferred research and engineering work

| PR | Topic | Head branch | Recorded head SHA | Disposition |
|---:|---|---|---|---|
| #53 | Cross-platform determinism and batch-sliced performance harness | `bench/batch-sliced-observe-fairness` | `6dcf3edfa43ea6ff04b53e6b8a01e9b905c4f6a8` | Deferred; retain branch for later consolidation |
| #63 | Thespis 0.6.0 SR-2 restore-and-continue gate | `benchmark/thespis-sr2` | `1e780eca9e3e301cbb02136a04ed780918374a1a` | Deferred; part of stacked benchmark series |
| #64 | Ghost 1.12.0 SR-2 restore-and-continue gate | `benchmark/ghost-sr2` | `308d9237b51cf40a9c0f4791315e312c6db42053` | Deferred; based on #63 branch |
| #65 | Linux x86_64 / ARM64 parity gate | `benchmark/cross-platform-parity` | `911f8b7550bd7cdf24774364854198606f94ae13` | Deferred; based on #64 branch; Apple Silicon remains unverified |
| #66 | Competitive benchmark protocol | `benchmark/competitive-landscape-protocol` | `3264c38a8364c4d90a98e87968265bb66e01472d` | Deferred; protocol work |
| #67 | Strict native decision replay comparison gate | `benchmark/decision-replay-gate` | `a62af7a60ca83911b0d86bf8c6b320ebfe0bb6bc` | Deferred; foundation for #68 |
| #68 | Native decision replay for SENTIENCE and Thespis | `benchmark/native-decision-replay` | `7bf9c0646ceea31686c8a65cc8cb72f20f9db24e` | Deferred; based on #67 branch |
| #88 | Domain-independent structured fact lifecycle | `feat/domain-independent-npc-fact-lifecycle` | `bbd19966d3faedd08ce29b906929c44823a39aaa` | Deferred; feature candidate for future NPC Brain consolidation |
| #93 | Isolated independent head-to-head benchmark lane | `research/independent-benchmark-v1` | `99ba8a5ab3d4f66dabab4f5431c7b3a699443d34` | Deferred; independent evaluation work |
| #94 | NPC full-world adversarial stress across 65 seeds | `research/npc-adversarial-stress-v1` | `35d22b27d2413a61a324dd4e1573a594372dcbd8` | Deferred; stress-test expansion |
| #100 | Paired source-trust calibration diagnostic | `research/trust-calibration-benchmark` | `ddc88ddeb66fe5de2c50457f638cf7b3abc5b70a` | Deferred; calibration research |
| #103 | End-to-end spy navigation win-rate benchmark | `research/spy-navigation-win-rate` | `d7d1586d267660b19e2b84d9543c24396447a894` | Deferred; draft explicitly requires broader environment families |
| #104 | Experimental collective knowledge foundation | `experiment/collective-knowledge-foundation` | `5547d71acc9fe87ec4e6a9e600f15092934c0dba` | Deferred; experimental integration |

## Closed without merge

| PR | Topic | Head branch | Recorded head SHA | Disposition |
|---:|---|---|---|---|
| #75 | Experimental 3D drone autonomy and PX4 SITL scaffold | `feat/drone-3d-px4-validation` | `d0b089bd2a74f1e4324c420cdddc7f3c751b0769` | Superseded administratively; branch retained |
| #77 | Unity asset package | `unity-asset-package` | `1985b11b7131acaa1776f1f4026751b91aa3e355` | Closed without merge; branch retained for selective future review |
| #78 | Drone sector test and experimental PX4 SITL scaffold | `fix-drone-sector-test` | `863655baa72af861a93b91a3bd02245e3f0b4a07` | Closed without merge; offline tests passed, but no PX4/Gazebo flight validation; branch retained |

## Merged

| PR | Topic | Head SHA | Merge commit | Disposition |
|---:|---|---|---|---|
| #116 | Native binary provenance guard, SBOM inventory, and cross-platform provenance workflow | `e5cf3d6f5609d80c8832d81c00a607e69248fb6b` | `c75d8eed1106b4f3d21e917bb8fdfd51a4879c10` | Squash-merged after its recorded CI checks passed |

## Final closure

- #115 — Closed without merge; superseded by #117. Original branch and commits retained.
- #117 — Merged squash after all required CI workflows passed. Merge commit: `e4cadd5c3a66391c0ad58ff59277a47b350836bd`.
- No pull requests remain open as part of this cleanup. All deferred branches were retained; no branch deletion was performed.

The commercial-readiness records are now on `main`, but the documents explicitly keep commercial readiness BLOCKED pending independent rights/chain-of-title review, binary provenance, resolved dependency/license inventories, reproducible customer deliverables, target validation, and operational/legal review. CI success is not commercial or legal clearance. No license grant or release was changed by this merge.

## Rules for resuming deferred work

1. Reopen or create a new PR from a retained branch only after reconciling it with current `main`.
2. Re-run current CI; historical green checks are not current acceptance evidence.
3. Consolidate overlapping work before opening replacement PRs.
4. Do not claim platform, model, flight, legal, or commercial validation beyond the evidence actually recorded.
5. This register preserves navigation and provenance; it does not assert that deferred work is complete or approved for release.
