# Read-only triage of open pull requests

Snapshot: 2026-12-28. This report is an advisory classification of the 13 open PRs observed in `Emadkoso/BURHAN`. No PR was closed, edited, rebased, or merged as part of this triage. Re-check status and CI before acting.

## Keep / Finish Next

| PR | Title | Rationale |
|---|---|---|
| [#249](https://github.com/Emadkoso/BURHAN/pull/249) | Portable Memory SDK commercial release gates | Product-readiness documentation is directly relevant to release governance; finish its explicit release gates before making commercial claims. |
| [#256](https://github.com/Emadkoso/BURHAN/pull/256) | Authenticated Railway Remote MCP deployment | A concrete integration/deployment path; finish security and deployment validation before calling it production-ready. |
| [#281](https://github.com/Emadkoso/BURHAN/pull/281) | BURHAN Intelligence Workspace v1 | A product-facing interface with explicit limitations; keep separate from the core policy gate and finish its own acceptance checks. |
| [#309](https://github.com/Emadkoso/BURHAN/pull/309) | End-to-end integration v1: unified cycle, execution audit, and deterministic replay | Closely related to this product front door; finish CI and replay validation. It was reported non-mergeable in the observed snapshot, so resolve that before review completion. |
| [#314](https://github.com/Emadkoso/BURHAN/pull/314) | Return policy conflict E2E scenario | Root of a stacked return-policy research chain; preserve its base scenario and finish validation. |
| [#315](https://github.com/Emadkoso/BURHAN/pull/315) | Authority-laundering return policy adversarial E2E | Stacked directly on #314; review only in chain order after #314. |
| [#316](https://github.com/Emadkoso/BURHAN/pull/316) | Hidden-origin source-dependence diagnostic | Stacked on #315; its expected diagnostic and explicit host-lineage limitation should be reviewed with its ancestors. |
| [#317](https://github.com/Emadkoso/BURHAN/pull/317) | Verified evidence-lineage ingestion into TII | Stacked on #316; finish lineage-ingestion tests before evaluating its dependent PR. |
| [#318](https://github.com/Emadkoso/BURHAN/pull/318) | Enforce verified evidence-lineage taint in unified decisions | Top of the same stacked chain, based on #317; do not treat it as independently mergeable onto main. |

**Stack relationship:** `#314 -> #315 -> #316 -> #317 -> #318`. The PR base/head metadata confirms each PR after #314 targets the preceding branch. Review and integrate in dependency order; do not reorder or close the chain based only on this summary.

## Park as Research

| PR | Title | Rationale |
|---|---|---|
| [#262](https://github.com/Emadkoso/BURHAN/pull/262) | Independent KAE verification and scalability qualification | Keep as a separate qualification/research track until its evidence and performance claims are independently reviewed. |
| [#276](https://github.com/Emadkoso/BURHAN/pull/276) | BTOL v1.0 turn-gated learning observer | Research/learning lifecycle work; it is not a prerequisite for the refund-policy product wedge. |
| [#290](https://github.com/Emadkoso/BURHAN/pull/290) | CEI persistent evidence-gated learning lifecycle | Separate persistent-learning capability; complete its targeted tests and scope review independently. |
| [#312](https://github.com/Emadkoso/BURHAN/pull/312) | Live Gemini medical research evidence audit v1 | Provider-backed synthetic research benchmark, not a product dependency; keep isolated from deterministic offline policy-gate claims. |

## Fix CI

No open PR was assigned exclusively to this category from the metadata available in this snapshot. #309 is listed under Keep / Finish Next because its integration/replay scope is strategically relevant; its non-mergeable state and pending validation should be addressed before completion.

## Candidate to Close / Superseded

None assigned. The available metadata does not establish that any open PR is superseded or safe to close. A close recommendation would require reviewing the full diff, dependency graph, and latest checks, not just titles and branch metadata.
