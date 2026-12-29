# BURHAN Product-Isolated CI Architecture

## Operating model

- Pull requests to `main` enter `.github/workflows/product-isolated-ci.yml`.
- `scripts/ci/detect_products.py` maps changed paths to product suites.
- Each selected product runs in its own GitHub Actions job and runner.
- Changes to CI routing, package/build metadata, shared vendor runtime, or unclassified source/test paths conservatively select every product.
- Documentation-only changes select no product test job; the router self-test still runs.
- `.github/workflows/ci.yml` remains the full-repository regression suite, scheduled nightly at 02:00 UTC and available through manual dispatch.
- Release-tag validation in `.github/workflows/release.yml` calls the reusable full `ci.yml` workflow, so release candidates still receive the complete legacy regression suite.

## Product routing inventory

| Product suite | Primary source ownership | Isolated checks |
| --- | --- | --- |
| NPC Brain | `burhan/core/native/`, NPC lifecycle, native bridge | C++17/C ABI on Ubuntu and Windows; Python ctypes/lifecycle on 3.9 and 3.12 |
| Agent Brain | Agent runtime, TII, belief/retrieval and semantic reasoning tests | `make test-agent` plus retrieval and semantic-understanding regressions |
| Policy Gate | `burhan_policy_gate/` | Complete Policy Gate unittest suite |
| Warrant | `burhan_warrant/` and Warrant tests | Engine/composition/pipeline and shadow-adapter tests |
| EBI | `ebi_v01/` | Complete EBI pytest suite |
| Evidence/ KAE | `gate_v01/`, KAE and evidence-registry tests | Signed gate, KAE, and adversarial evidence regressions |
| Truth evaluation | `burhan/truth/` | Truth module and frozen evaluation tests |
| C# / Unity | C# harness and Unity bridge/package | .NET lifecycle, portable fallback, grid-boundary, package provenance |
| Shared runtime | CEI and shared cognitive-kernel contracts | Shared SDK and unified-kernel integration tests |
| Research / simulation | `research/`, simulation suites | QMS-METHQAL, embodied and CIM regression tests |
| Python package | Packaging, CLI and SDK distribution contracts | CLI, portable-memory SDK, version metadata, sdist/wheel build and twine check |

## Stable merge gate

The workflow ends with one stable check named **Product CI gate**. It verifies change detection, the routing self-test, the changelog contract on pull requests, and every suite selected by the router; intentionally skipped, unselected product jobs do not count as failures. Configure this stable check as a required status check in the repository ruleset before treating the new CI as an enforced merge gate.

## Verified cross-product dependencies

The import review found concrete runtime edges from Policy Gate into:
- `burhan_warrant.engine` (Warrant status contract),
- `ebi_v01.spec` and `udt_v01.adapters.ebi_adapter` (EBI transition evaluation),
- `gate_v01.gate`, `gate_v01.policy`, and `gate_v01.warrant_adapter` (signed evidence gate),
- `burhan.kae_evidence_kernel` and `burhan.tii` (KAE and TII cognitive components).

The router therefore fans out as follows:
- Warrant source changes → Warrant + Policy Gate.
- EBI source changes → EBI + Policy Gate.
- UDT adapter changes → EBI + Policy Gate.
- Gate v01 changes → Evidence/KAE + Policy Gate.
- KAE source changes → Evidence/KAE + Policy Gate.
- TII source changes → Agent Brain + Policy Gate.
- Native core/bridge changes → NPC native/Python + Unity package provenance checks.

These edges are based on imports observed in the current source files, not directory names alone. Other unclassified `burhan/` paths remain fail-safe and select all suites.

## Dependency and fallback rules

1. A product-owned path selects that product's suite.
2. A shared native core path selects NPC and native validation.
3. Shared cognitive runtime paths select the shared-runtime suite.
4. Root package metadata and CI infrastructure changes select every suite.
5. An unclassified path under source or tests selects every suite. This is intentional fail-safe behavior; add a narrower rule only after reviewing imports and test ownership.
6. Live-model/provider benchmarks and deployments are not triggered by this router. They remain explicitly invoked workflows and must not be silently enabled by routine CI.

## Coverage preservation

The previous full `ci.yml` job graph is retained intact as the nightly/manual full-regression safety net. The new router is additive in coverage definition: it chooses focused PR checks while preserving the full legacy execution path. No test file or assertion is removed or weakened by this change.

## Known limitations at introduction

- The first routing map is deliberately conservative. Some mixed root-level tests and unknown paths fan out to all product suites until ownership is proven. Existing focused PDF-ingestion and semantic-understanding workflows remain separate because they provide additional integration/platform coverage.
- Native macOS CI is not claimed: the existing NPC baseline defers macOS hosted-runner execution. Ubuntu and Windows are the currently validated native targets.
- The active `Protect main` ruleset requires pull requests and blocks branch deletion/non-fast-forward updates, but it currently contains no required status-check rule. The GitHub connection cannot read the separate branch-protection endpoint or edit rulesets. Therefore `Product CI gate` exists and is validated by Actions, but it is not yet enforced as a required merge check; repository administration must add it to the ruleset.
- A successful routing self-test proves the classifier's test cases, not that every historical product dependency has been exhaustively discovered. Nightly full regression remains mandatory during the migration.

## Manual operation

Use Actions → BURHAN Product-Isolated CI → Run workflow, then choose one product or `all`. This workflow does not call live model providers or publish artifacts to external package registries.
