# Read-only triage of open pull requests

Snapshot: 2026-12-28, after opening PR #319. This report classifies all 14 open PRs observed in `Emadkoso/BURHAN`. No pre-existing PR was closed, edited, rebased, or merged. Re-check status and CI before acting.

## Keep / Finish Next

| PR | Title | Rationale |
|---|---|---|
| [#319](https://github.com/Emadkoso/BURHAN/pull/319) | BURHAN Policy Gate v0.1.0 — refund policy product front door | This is the current product-facing delivery branch; finish runtime validation and review before merge. |
| [#281](https://github.com/Emadkoso/BURHAN/pull/281) | BURHAN Intelligence Workspace v1 | A product-facing interface with explicit limitations; keep separate from the policy gate and finish its own acceptance checks. |
| [#314](https://github.com/Emadkoso/BURHAN/pull/314) | Return policy conflict E2E scenario | Root of a stacked return-policy research chain; preserve its base scenario and finish validation. |
| [#315](https://github.com/Emadkoso/BURHAN/pull/315) | Authority-laundering return policy adversarial E2E | Stacked directly on #314; review only in chain order after #314. |
| [#316](https://github.com/Emadkoso/BURHAN/pull/316) | Hidden-origin source-dependence diagnostic | Stacked on #315; review its diagnostic and host-lineage limitation with its ancestors. |
| [#317](https://github.com/Emadkoso/BURHAN/pull/317) | Verified evidence-lineage ingestion into TII | Stacked on #316; finish lineage-ingestion tests before evaluating its dependent PR. |
| [#318](https://github.com/Emadkoso/BURHAN/pull/318) | Enforce verified evidence-lineage taint in unified decisions | Top of the same stacked chain, based on #317; do not treat it as independently mergeable onto main. |

**Stack relationship:** `#314 -> #315 -> #316 -> #317 -> #318`. PR base/head metadata confirms each PR after #314 targets the preceding branch. Review and integrate in dependency order; do not reorder or close the chain based only on this summary.

## Fix CI

| PR | Title | Rationale |
|---|---|---|
| [#249](https://github.com/Emadkoso/BURHAN/pull/249) | Portable Memory SDK commercial release gates | GitHub reported `mergeable=false` in this snapshot; resolve mergeability/check status before release-gate review. |
| [#256](https://github.com/Emadkoso/BURHAN/pull/256) | Authenticated Railway Remote MCP deployment | GitHub reported `mergeable=false`; resolve branch integration and deployment checks before completion. |
| [#262](https://github.com/Emadkoso/BURHAN/pull/262) | Independent KAE verification and scalability qualification | GitHub reported `mergeable=false`; resolve integration/check status, then resume the separate qualification review. |
| [#276](https://github.com/Emadkoso/BURHAN/pull/276) | BTOL v1.0 turn-gated learning observer | GitHub reported `mergeable=false`; resolve integration/check status before research review. |
| [#309](https://github.com/Emadkoso/BURHAN/pull/309) | End-to-end integration v1: unified cycle, execution audit, and deterministic replay | GitHub reported `mergeable=false` and validation was pending; resolve mergeability and replay/CI checks before completion. |

## Park as Research

| PR | Title | Rationale |
|---|---|---|
| [#290](https://github.com/Emadkoso/BURHAN/pull/290) | CEI persistent evidence-gated learning lifecycle | Separate persistent-learning capability; complete its targeted tests and scope review independently. |
| [#312](https://github.com/Emadkoso/BURHAN/pull/312) | Live Gemini medical research evidence audit v1 | Provider-backed synthetic research benchmark, not a product dependency; keep isolated from deterministic offline policy-gate claims. |

## Candidate to Close / Superseded

None assigned. The available metadata does not establish that any open PR is superseded or safe to close. A close recommendation would require reviewing the full diff, dependency graph, and latest checks, not just titles and branch metadata.
