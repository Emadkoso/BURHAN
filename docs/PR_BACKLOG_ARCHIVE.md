# Pull Request Backlog Archive

This register records deferred or superseded pull requests closed during the backlog cleanup on 2026-12-18. Closing a PR is an administrative decision only: it does not merge, delete, or rewrite its head branch or commits. The branch and head SHA below are retained as recovery references. Reopening remains possible.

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

## Superseded pull request

| PR | Topic | Head branch | Recorded head SHA | Disposition |
|---:|---|---|---|---|
| #75 | Experimental 3D drone autonomy and PX4 SITL scaffold | `feat/drone-3d-px4-validation` | `d0b089bd2a74f1e4324c420cdddc7f3c751b0769` | Superseded administratively by the newer #78 follow-up; compare both before any future merge. Branch retained. |

## Still open after cleanup

- #77 — Unity asset package; retained for separate review.
- #78 — Fix drone sector test; retained as the current drone follow-up. This is not evidence of real-aircraft validation.
- #115 — Commercial-readiness documentation and root-cause register; not merged.
- #116 — Technical provenance and SBOM remediation; not merged.

## Rules for resuming deferred work

1. Reopen or create a new PR from the retained branch only after rebasing or reconciling it with current `main`.
2. Re-run current CI; historical green checks are not current acceptance evidence.
3. Consolidate overlapping work before opening replacement PRs.
4. Do not claim platform, model, flight, legal, or commercial validation beyond the evidence actually recorded.
5. This register preserves navigation and provenance; it does not assert that deferred work is complete or approved for release.
