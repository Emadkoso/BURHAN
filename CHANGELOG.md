## Unreleased — Packaging cleanup

- Remove the redundant top-level `project.web` field; the `web` extra remains in `project.optional-dependencies`.

## Unreleased — Runtime packaging and validation

- Include EPLI and Policy Gate in the Python wheel and add an installed-wheel smoke workflow.
- Reject non-boolean JSON values in Policy Gate transition flags instead of coercing them by truthiness.

## Unreleased — Research V30

- Add an experimental bounded arithmetic rule-discovery prototype and held-out example tests. Research only; not an independent blind benchmark or evidence of general intelligence.

## Unreleased — Research V29

- Add experimental polynomial hypothesis expansion and held-out validation on top of V28. Research only; comparative performance remains unverified.

## Unreleased — Research V28

- Add experimental active inquiry with bounded-error hypothesis elimination and unresolved outcomes. Research only; no production integration.

## Unreleased — Evidence Preservation and Lazy Ingestion (EPLI)

- Add the isolated EPLI package with manifest validation, bounded extraction, derived-span tracking, and filesystem/SQLite-backed evidence storage.
- Reject unsafe storage object keys, including traversal paths, before accepting a manifest.
- Preserve valid derived spans when an individual span is invalid, while retaining extractor identity/version consistency checks.
- Add focused core, adversarial, recovery/retention, and benchmark tests for the EPLI package.

## Unreleased — Azwaj Pairing Protocol (APP) v0.1.1

- Remove synthetic benchmark error-detection and safety-rate metrics that were inferred from fixture labels rather than produced by an implemented proposal validator.
- Restrict benchmark reporting to the observed pairing decision and elapsed time for one fixed synthetic fixture.
- Reject non-finite or invalid thresholds, weights, and interaction metrics; document deterministic lexicographic tie-breaking for equal-scoring candidates.

## Unreleased — Azwaj Pairing Protocol (APP) v0.1.0

- Add a standalone, zero-dependency pairing protocol with explicit complement validation, bounded scoring, generativity evaluation, and fail-closed unpaired/imbalanced states.
- Add deterministic synthetic benchmark coverage and standard-library unit tests; benchmark fixtures are not empirical model evaluations or general AI-safety evidence.

## Unreleased — Unity NPC Brain package release preparation

- Record the Unity 2021.3 managed NPCBrain qualification scene, deterministic Tilemap obstacle avoidance, and goal-arrival acceptance.
- Document owner-confirmed clean-project import/compile and Windows/Linux Player builds separately from Player runtime qualification.
- Clarify the shipped native bridge scope as Linux x86_64 only; Windows and macOS native bridges are not included.
- Correct package LICENSE and NOTICE file references and remove the unsupported Windows native DLL claim; preserve the existing changelog history.

## Unreleased — NPC Brain six independent keys and six independent goals

- Add an isolated Unity 2021.3.45f1 acceptance project with a 32x32 NavMesh arena, six independent lanes, six unique NPC starts, six unique keys, and six unique goals.
- Bind each managed NPCBrain observation to only that NPC's assigned key and goal; enforce the same one-to-one assignment predicates at runtime collection and completion boundaries.
- Validate all twelve start→key and key→goal NavMesh route legs before the simulation and add PlayMode acceptance for 6/6 physical movement, key collection, and goal arrival.
- Add negative regressions for duplicate key coordinates, duplicate goal coordinates, cross-assigned key collection, and cross-assigned goal completion. The new Unity PlayMode tests remain pending Unity Editor execution; CI is not treated as runtime evidence.

## Unreleased — NPC Brain physical Unity movement acceptance

- Extend the six-NPC Play Mode acceptance test beyond decision production and tick progression: require at least one real Unity Transform to move from its post-NavMesh-spawn position through the brain-selected command and MovementExecutor/NavMeshAgent path.
- Expose a read-only moved-NPC count for acceptance diagnostics and document the physical movement requirement.
- This is an authored acceptance check; it is not reported as passing until executed in Unity 2021.3.45f1 with Test Runner results and Editor logs.

## Unreleased — NPC Brain Unity end-to-end acceptance

- Introduce a narrow managed adapter interface at the existing NPC bridge boundary so Edit Mode tests can drive observation, decision, and feedback paths without loading the native library; the production adapter remains the sole native ABI implementation.
- Exercise capture rejection/null frames, executor failure and exception mapping to the issued decision ID, duplicate decision rejection, unknown feedback rejection, and exactly-once terminal feedback queueing.
- Deduplicate terminal feedback before enqueue so repeated host callbacks cannot submit the same final result twice; preserve the no-managed-movement-fallback behavior when the native adapter is unavailable.
- These are authored Unity Edit Mode regressions; they are not reported as executed until Unity Test Runner XML and Editor logs are available.
## Unreleased — NPC Brain managed lifecycle and decision registry tests

- Add Edit Mode tests for managed NPCBrain episode reset, source-trust preservation/discard, zero and duplicate decision IDs, unknown decisions, and exactly-once terminal feedback consumption.
- Keep native adapter persistence and native-backed bridge failure behavior outside managed C# test claims; Unity Editor execution remains unverified until Test Runner logs are captured.


- Expose read-only runtime diagnostics for the six-NPC Unity qualification demo.
- Add a Play Mode acceptance test that verifies six independent managed NPCBrain instances spawn on the runtime NavMesh, each produces a decision, and the cognitive loop continues ticking.
- Require the six-NPC Play Mode test to prove six distinct managed NPCBrain objects by reference identity, not merely six non-null references.
- Document the Unity Editor Test Runner procedure and explicitly distinguish managed C# demo coverage from native adapter / Windows P/Invoke coverage.
- Unity Editor execution remains an explicit external qualification requirement; CI success is not represented as Unity Play Mode evidence.

## Unreleased — Enforced Product CI gate

- Run Product-Isolated CI on pushes to `main` so merge commits receive an independent post-merge result, while retaining pull-request checks and the nightly full regression suite.
- Extract the Product CI gate into a fail-closed validator with positive and negative acceptance tests for missing selections and unsuccessful required jobs.
- Document the repository ruleset configuration needed to require the exact `Product CI gate` status check, including the existing bypass-authority caveat.

- Separate deterministic concurrent receipt coalescing (five controlled rounds) and cancellation-recovery checks from the network performance benchmark.
- Use paired, order-balanced ten-repeat measurements with nanosecond monotonic timing, warm-up, raw per-run percentiles, throughput, publication counts, and predeclared aggregate acceptance criteria.
- Make Product CI gate reject missing or malformed product-selection outputs; selected jobs must still conclude exactly `success`.

## Unreleased — Product-Isolated CI Architecture

- Route pull-request validation to dedicated reusable product workflows using a conservative changed-path classifier and dependency-aware fan-out.
- Retain the complete repository CI suite as a nightly and manually dispatched regression safety net; reuse isolated product suites for release-tag validation.
- Scope broad legacy pull-request workflows to their owning products and preserve the changelog contract.

## Unreleased — Adversarial async checkpoint performance validation

- Add repeated 2/4/8-caller asynchronous HTTPS checkpoint benchmarks with per-run P50/P95/P99, throughput, publication counts, paired order balancing, warm-up, and aggregate statistical acceptance.
- Add deterministic latency jitter, repeated CAS conflicts, pre-CAS outage, lost acknowledgement after remote commit, missing read-back, restart recovery, receipt-signature checks, and checkpoint-head verification.

## Unreleased — Optimistic concurrent checkpoint commit

- Replace the network-held SQLite write lock with optimistic external compare-and-set and bounded conflict retries; no fixed coalescing delay is introduced.
- Refresh the receipt-ledger snapshot after the anchor read so receipts committed during network latency can share one checkpoint naturally.
- Accept a concurrent winner only after validating the exact local ledger prefix and reading back the confirmed external head; preserve fail-closed rollback, fork, outage, and ambiguous-read behavior.
- Add multiprocess 2/4/8 acceptance against a separate SQLite HTTPS anchor, signed receipt verification, latency percentiles, throughput, and successful checkpoint-publication counts; require P95 and throughput improvement over the frozen serialized baseline.

## Unreleased — Independent adversarial checkpoint acceptance

- Add independent two-process Policy Gate acceptance against one shared receipt SQLite database and a separate HTTPS anchor database; verify signed receipts, fail-closed retries at publish/read-back boundaries, and report baseline versus concurrent-load latency percentiles and throughput.

## Unreleased — Synchronous external checkpoint commit

- Require an authenticated external checkpoint acknowledgement and read-back verification before returning completed decisions or stored receipts when checkpoint-required mode is enabled.
- Serialize snapshot-and-anchor operations across processes with a SQLite write reservation; require idempotency keys and a stable receipt-signing secret, re-confirm pending receipts on retries, and reject divergent restored-ledger prefixes.
- Keep commit status in an HTTP response header so the signed receipt remains byte-for-byte verifiable; fail closed on anchor outage, ambiguous acknowledgement, conflicting heads, or local rollback.
- Add HTTPS integration coverage for acknowledgement loss, retry, outage, concurrent commit callers, stale restore, and the HTTP 503-to-200 idempotent recovery path.
## Unreleased — End-to-end checkpoint recovery regression

- Exercise the production HTTPS checkpoint client against the SQLite reference service using separate receipt and anchor databases.
- Verify checkpoint persistence across anchor service restart and fail-closed detection when restoring a consistent but older receipt-database backup after a newer external checkpoint.

## Unreleased — Independent checkpoint service reference implementation

- Add a stdlib HTTP service backed by SQLite WAL with durable transactional compare-and-set, append-only checkpoint history, per-tenant bearer-token isolation, bounded request parsing, and sanitized responses.
- Add real loopback HTTP integration tests for concurrent CAS, restart durability, tenant isolation, authentication, rollback, idempotency, malformed requests, and body limits.
- Bind only to loopback and document external TLS termination, separate-host trust requirements, operational release gates, and the fact that this reference service is not a deployed independent anchor.

## Unreleased — HTTPS external checkpoint anchor client

- Add a stdlib HTTPS checkpoint-anchor client with default TLS certificate/hostname verification, bearer authentication, redirect rejection, bounded response bodies, and finite timeouts.
- Define GET/POST wire contract with explicit atomic compare-and-set preconditions; distinguish remote CAS conflicts from service outages and validate every returned checkpoint.
- Add transport-contract tests and deployment documentation; explicitly do not claim a remote server or independent production anchor is included.

## Unreleased — Policy Gate checkpoint outage error contract

- Align checkpoint publication failures with the documented `checkpoint_anchor_unavailable` error so read and write outages fail closed consistently.

## Unreleased — Policy Gate external receipt checkpoint contract

- Add a stable receipt-store identity and deterministic SHA-256 chain snapshot over ordered receipt records.
- Define an external checkpoint anchor protocol with monotonic compare-and-set publication and explicit verification outcomes for rollback, tail truncation, stale checkpoints, and content mismatch.
- Add regression coverage for unchanged ledgers, tail deletion, same-sequence replacement, stale checkpoints, and missing anchors.
- Do not bundle or claim a production remote anchor: the in-memory anchor is a test double, and production requires independently controlled storage and credentials.

## Unreleased — Refund Evidence Gate idempotent decisions

- Add optional `Idempotency-Key` support to decision and demo POST requests; identical retries replay the original signed receipt, while key reuse with a different canonical request returns HTTP 409.
- Persist only SHA-256 hashes of idempotency keys and request fingerprints; add an online SQLite migration and a unique partial index so concurrent retries cannot create duplicate receipts.
- Preserve legacy behavior when the header is absent and add HTTP regressions for replay, payload mismatch, invalid keys, and concurrent duplicate submissions.

## Unreleased — Refund Evidence Gate deployment hardening

- Require a minimum 32-byte bearer token before binding the Policy Gate HTTP service to a non-loopback interface; protect decision and receipt endpoints with constant-time token comparison.
- Keep the synthetic demo endpoint loopback-only, reject non-JSON and incomplete request bodies, and add no-store/nosniff response headers.
- Add deployment-boundary regression tests and document remaining limits, including the need for TLS termination, tenant isolation, rate limiting, external audit checkpoints, and independent security testing.

## Unreleased

- Research: retain explicit negated age-order premises, detect conflicts with positive paths, and add regression tests. Bounded grammar only; no general language-understanding claim.

- Add opt-in CI integration test for pinned public PDF ingestion through registry, KAE, policy gate and TII; test host pins content, not publisher identity.

- Add document-derived title claim regression fixtures for the cognitive gate (not PDF ingestion).

- Test cognitive conflict receipts and rejection of client-supplied trusted bindings over HTTP.

- Document optional cognitive gate activation and host trust boundaries.

- Add experimental host-bound KAE/TII decision gate adapter and HTTP integration tests; require authenticated claim support without overriding base policy blocks. Keep the adapter opt-in pending validation.

- Add bounded, host-allowlisted HTTPS PDF/DOCX source retrieval with redirect rejection, format signature checks and content-bound event IDs. DNS pinning and persistent version history remain out of scope; hosts must enforce network egress policy.

## Unreleased — Evidence source-to-registry pipeline v1
- Add a host-orchestrated pipeline that connects configured source connectors to the existing Evidence Ingestion Gateway without bypassing source authentication, extraction, exact-span checks, signing, expiry, replay protection, or persistence.
- Return signed-record metadata and digests without exposing fetched raw bytes; propagate fetch and admission failures without registry writes.
- Add offline end-to-end pipeline tests for successful native HMAC verification, fetch failure, malformed connector payload, and source-authentication rejection.
- Document host configuration and retain explicit limits: no crawler/scheduler, no semantic truth verification, and no network sandbox.


- Add bounded PDF and DOCX extraction, canonical JSON/text extractors, and an exact-host-allowlisted HTTPS JSON API connector with redirect rejection, response-size limits, secret-safe provenance, and an end-to-end signed evidence ingestion test. Keep all parser/network dependencies optional through the `ingestion` extra.

- Add a host-controlled evidence ingestion gateway that authenticates source identity, extracts supplied bytes through trusted host callbacks, checks cited spans, signs content hashes and provenance, enforces expiry and size limits, and blocks replayed source-event IDs atomically in SQLite.

- Add a durable SQLite evidence registry and host-only resolver for agent evidence references, with immutable signed records, revocation tombstones, expiry enforcement, exact Warrant/EBI reference binding, and runtime rejection/requeue audit coverage.

- Add a host-controlled evidence verification bridge for governed agent results, integrating signed registry verification, native Warrant/EBI/GATE evaluation, and UDT engine replay. Preserve host-only trust anchors and independent governance review.

## Unreleased — Persistent Governed Agent State

- Persist the governance roster, task lifecycle, conflict records, and governance hash-chain snapshot atomically in SQLite; restore and verify them when the runtime restarts.
- Keep host-authorization callbacks out of serialized state and require the host to inject them again at startup.
- Fail closed on malformed or tampered snapshots and roll in-memory governance back to the last durable snapshot when a state commit fails.
- Add restart-recovery and corruption regression tests; document that a local snapshot digest is not an external signature and does not protect against privileged full-database rewrites.

## Unreleased — Governed Agent Runtime

- Add a host-controlled runtime that invokes explicitly injected role workers through the multi-agent governance kernel; bound concurrent execution to 1–100 workers and preserve deterministic result ordering.
- Add a durable SQLite append-only SHA-256 event journal with event-chain and stored-head verification; document that full-database privileged rewrites remain outside this integrity guarantee.
- Fail closed for missing workers and malformed evidence-bearing outputs, journal execution failures, and release failed assignments back to the queue for host-controlled retry.
- Keep model/provider credentials, arbitrary tools, review approval, merge authority, and repository write capabilities outside worker callables. Governance state is persisted in SQLite and restored with snapshot and event-chain verification.

## Unreleased — Multi-Agent Governance Kernel

- Add a provider-neutral multi-agent control plane with ten specialized role families, deterministic roster scaling up to 100 agent identities, capability-based task assignment, evidence-bearing result submission, risk-tiered independent review (including provenance and security review for high/critical work), host-authorized conflict resolution and merge approval, and an in-memory hash-chain audit with head verification. Agent identities are not live model workers; external execution, persistent audit, and distributed scheduling remain host responsibilities.
- Add focused governance tests to the default Agent Brain test target and document the module's explicit trust and execution boundaries.

## Unreleased — Premium Live Demo UI

- Redesign the Policy Gate landing page with a responsive dark visual system, evidence pipeline, scenario cards, and structured audit display. Preserve existing server-side engines and receipt verification.

## 2026-12-28 — BURHAN Policy Gate landing page and quickstart

- Rewrite the root README as a complete first-visit guide covering the evidence and decision boundary, four Policy Packs, local Python and Docker quickstarts, HTTP API, architecture, repository map, and explicit security and assurance limits.
- Expand the Policy Gate Web Demo with implementation-aligned usage guidance, pack descriptions, API examples, and visible safety boundaries; retain the dependency-free HTML, CSS, and vanilla JavaScript implementation.
- Add HTTP regression assertions for the complete landing page and checks that receipt-signing and evidence-issuer secrets are not exposed in the served HTML.

- Add versioned refunds, legal-compliance, medical-research, and custom Policy Packs to BURHAN Policy Gate; expose `/domains`, domain-aware demo scenarios, signed receipt domain/version metadata, and a live domain switcher. Preserve native Warrant/EBI/GATE enums and server-side evidence signing; add E2E coverage for all demo scenarios and explicit legal/medical disclaimers.

- Add the executive Policy Gate demo UI with server-side evidence signing, allow/conflict/unknown/tampered scenarios, live receipt verification, and HTTP coverage. The demo uses the existing policy engine and receipt store; it does not execute refunds or payments.

- Add the stdlib-only BURHAN Policy Gate v0.1.0 refund/return/dispute adapter with Warrant and EBI decision boundaries, HMAC-authenticated SQLite WAL receipts, replay verification, HTTP endpoints, offline demo, tests, Docker packaging, and deployment/security limitations. The adapter records decisions only; it does not execute refunds or payments. Frozen Warrant and EBI engines remain unchanged.

- Add a dedicated `inventory_ops` scope family with a generic `inventory_location` scope; bind the clean-control fixture consistently across its signed evidence, request, and EBI claims while retaining the concrete room in context binding. Extend scope-algebra invariants and run them in CI.

- Add six adversarial Evidence-to-Decision v2 scenarios covering signed-but-wrong-scope evidence, majority-vote conflict preservation, expired attestations, Gemini-proposed cross-language conflict extraction, transaction-context replay binding, and a same-scope clean control. Extend HMAC payload binding to optional operation context and expiry metadata; add deterministic regression tests. All actions in the harness are simulated and no live provider call is made in CI.

- Add UDT execution events for successful, failed, and permission-only host outcomes; require complete Warrant/EBI engine replay in the offline evidence-to-decision demo; and add deterministic end-to-end tests for success, evidence conflict, attestation tampering, execution failure, and non-execution.

## [Unreleased]

### Full-kernel cross-component integration v1
- Configure the offline signed-evidence demo with an explicit exact-match semantic-parser fixture; unexpected claims abstain, preserving the kernel's fail-closed default without requiring a live model.
- Add offline interaction coverage for frame-local entity identity, branch isolation/taint expectations, explicit semantic-parser abstention, conflict-to-resolution history, and checkpoint-backed UDT tamper/truncation detection.
- Make `UnifiedCognitiveKernel` fail closed when semantic parsing explicitly abstains; abstention is recorded in UDT and cannot proceed to Warrant, EBI/GATE authorization, or execution.
- Keep frozen `burhan_warrant/engine.py` and `ebi_v01/engine.py` unchanged; all fixtures are synthetic and CI requires no paid live API calls.
- Bind AL-MIZAN evidence eligibility to the exact frame-local mention-ID set and require Warrant issuer signatures to cover the semantic-frame ID, exact mention set, claim digest, evidence ID, source, span, and polarity; stale cross-frame evidence and signed-attestation replay are rejected before Warrant/GATE execution.
- Persist dependency taint in shared TII working memory and propagate it transitively only across verified directed `depends_on` edges. Descendants fail closed while unrelated branches remain eligible; strict expected-failure markers for these two gaps are removed.



- Clarify the benchmark's deterministic-rule-oracle boundary, include the exact eight input records in the hashed report, and expose the optional Gemini baseline temperature through `--temperature` (default `0.7`).

- Add the deterministic Silent Proof Benchmark with eight silent structured-record cases, offline Warrant/GATE execution, Arm C HMAC forgery and tamper probes, UDT replay checks, focused tests, and an explicitly opt-in Gemini baseline that is excluded from CI.

- Add a deterministic one-command signed-evidence → Warrant → EBI → GATE → UDT walkthrough and document the distinction between trace integrity/gap verification and full engine re-execution.

- Add an out-of-band trusted-issuer evidence attestation verifier and make GATE hard-block verified premises lacking a valid, non-revoked signed registry record, including in shadow mode. Add adversarial acceptance coverage and CI execution.
- Add end-to-end acceptance coverage for UDT trace-chain integrity and replay limits, explicit parser abstention without decision promotion, and frame-local entity identity without host-approved linking.
- Extend UnifiedCognitiveKernel to invoke the validated semantic-frame boundary, persist frame-local entity mentions in the shared TII-backed EntityIdentityLedger, expose trusted-source-only temporal fact writes through FactLifecycleManager, and optionally attach Agent Brain to the same TII state while tracing its output as untrusted; add deterministic tests for these boundaries.
- Add an opt-in UnifiedCognitiveKernel facade composing TII observation/decision lifecycle, KAE evidence verification, AL-MIZAN, semantic Truth verification, Warrant, EBI, UDT and GATE; add offline integration tests and package the required top-level modules. The facade preserves fail-closed host attestations and does not invoke paid model APIs.
- Prevent Warrant Engine v1 from returning unconditional `JUSTIFIED` when upstream truth is `CONTESTED` or `UNKNOWN`; preserve the upstream state and add regression coverage.
- Add official-schema offline `LongMemEval` adapter (`burhan_core/longmemeval_burhan_core_adapter.py`) over `BurhanKernel` with deterministic bitemporal slot lookup, BM25 retrieval, integrity verification, strict abstention, and a 5-item schema smoke test.
- Accept optional `service=None` kwarg in `integrations/burhan-mcp/tests/test_http_server.py` monkeypatch lambdas to match `create_server(service=memory_service)` in `burhan_mcp/http_server.py`.
- Fix cognitive-cycle restoration in `NPCBrain.from_dict()` (rebind `cognitive_cycle` and `evidence_kernel` to the restored `TIIEngine` and persist runtime counters/pending decision IDs) and ignore wall-clock `recorded_at` inside comparison hashes in `SentienceAdapter` and SR2 tests, preserving tamper detection in `burhan/cognitive_cycle.py`.
- Archive legacy root docs (`AGENT_BRAIN_README.md`, `AUDIT_REPORT.md`, `EXPERIMENT_LOG.md`) under `docs/archive/`, update `docs/README.md` links, and ignore generated `results/*.log` files.
- Convert 15 non-core/research/scheduled GitHub Actions workflows to manual-only `workflow_dispatch` (preserving inputs and keeping all workflow files intact) to reduce automatic CI usage on pull requests and pushes while keeping core CI workflows active.
- Add isolated stdlib-only unified `burhan_core` prototype (`burhan_core/burhan_core.py`) and 8-test verification suite (`burhan_core/test_burhan_core.py`) covering dual-hash replay, bitemporal facts, anti-Sybil issuer resolution, fail-closed policy helpers, and task state-machine guards, without modifying `burhan/` or breaking `from burhan import NPCBrain`.
- Add an offline synthetic-data backup/restore evidence rehearsal for MCP memory, KAE ledger, and trusted-key files; verify SHA-256 manifest integrity and fail closed on missing or modified files. This is a filesystem-level test harness, not a cloud backup or production recovery guarantee.

- Add a two-customer MCP service isolation regression covering memory recall, independent KAE ledgers, per-customer trusted issuer keys, and persistence across service restart; this validates application-level separation under distinct configured paths, not cloud infrastructure isolation.
- Harden the MCP single-tenant deployment profile: resolve memory, KAE ledger, and trusted-key paths and reject normalized, symlink, or hard-link aliases; add path-isolation regression tests and document per-customer deployment boundaries and release gates.

- Add host-injected runtime invariant policy enforcement for MCP operations, preserve fail-closed behavior when the policy provider is missing or fails, and add regression coverage for request-supplied grant rejection, disabled writes, testimony coverage classification, and stdio subprocess execution.

- Add `CognitiveIntegrationSDK`, a unified host-facing facade over the existing Agent/NPC/embodied cognitive-cycle contracts, with fail-closed observations, explicit host attestations, advisory-only decisions, supported-only memory projection, audit access, cross-runtime contract tests, and integration documentation.
- Add the BURHAN developer CLI (`burhan demo`, `burhan doctor`, and JSON diagnostics), contract tests, and a developer-platform guide that documents current runtime surfaces and host-owned trust/execution boundaries.
- Correct root NOTICE path and add the standard Apache-2.0 license text for files carrying explicit Apache headers; include that text in the Unity customer archive workflow and enumerate the two Apache-noticed demo scripts. Add a preliminary file-level rights register and record the active legacy runtime_vendor/burhan comparison; no historical grants or source files are removed or relicensed.


- Replace KAE's per-append full-ledger index rebuild with validated one-event incremental index application; cache deterministic evaluations as immutable zero-copy read snapshots between writes; retain full replay for restoration/audit; add differential replay-parity and cache-invalidation tests plus append/restore/read-scaling benchmarks.

- Complete the shared Agent/NPC/robot cognition-cycle bridge: add one TII-backed coordinator for observation journaling, KAE verification, advisory decision assessment, feedback, and supported-only memory projection. Persist KAE hash-chain events inside TII snapshots; automatically journal Agent Brain turns and embodied Observe/Decide/Feedback; preserve NPC evidence and memory across episode resets. Keep model outputs unverified by default and all execution authority host-owned. Add snapshot round-trip, reset-retention, conflict, and cross-runtime lifecycle tests.

- Add a shared, instance-isolated KAE evidence service to UniversalAgentBrain, NPCBrain, and the robot-domain embodied adapter. Preserve UNKNOWN-by-default verification, four-valued conflict states, provenance, revocation, and ledger-integrity checks; keep model/tool authorization and robot execution host-owned. Add cross-runtime conformance tests.

- Add a reproducible three-minute MCP/KAE challenge covering untrusted-input non-promotion, rejection of client-supplied trust metadata, and Ed25519-signed opposing evidence producing an explicit CONFLICT state. Add first-wave Show HN and social-post drafts, engineer outreach copy, a factual screen-recording plan, 30-day validation targets, and explicit multi-tenant launch gates. Documentation only; no public multi-user service is claimed.

- Restore the authenticated Streamable HTTP transport for the BURHAN MCP adapter, expose a health endpoint for hosting-platform checks, declare the HTTP runtime dependencies and CLI entrypoint, and add focused HTTP authentication/health tests.

- Add an isolated research prototype for the KAE Evidence–Argumentation Kernel: source/content verification separation, root-source lineage, multiple justification paths, four-valued support/refutation states, evidence-backed undercuts, scope-aware evaluation, and a hash-chained event ledger. Keep the prototype outside production retrieval; full recursive Dung argumentation, trusted identity verification, temporal validity, durable concurrent storage, and independent comparative evaluation remain future work.

- Add the provider-agnostic BURHAN Portable Memory & Evidence SDK facade over the existing UniversalAgentBrain and FactLifecycleManager, with stable agent identity, persistent snapshots, provenance-aware recall, explicit fact revision, bounded compact context, an offline provider-switching demo, focused tests, and a quickstart. This is an initial SDK facade; broad prompt-injection resistance and full repository integration remain unclaimed.


- Add TII schema v6 canonical entity identity registry and persistent semantic-frame ledger; preserve frame-local mentions, require explicit host-approved links/merges, support audited splits, and reject implicit identity assignment from lexical or embedding similarity.
- Integrate Agent Brain frame ingestion and authorized host APIs for entity registration, mention linking, candidate review, merge, split, and resolution; bound all registries and retain schema v3-v5 migration compatibility.

## Unreleased\n- Add a matched offline cognitive-cycle benchmark across Agent Brain, NPCBrain and robotics, measuring UNKNOWN/SUPPORTED/CONFLICT handling, memory withholding, audit integrity, per-runtime latency and TII snapshot growth. — Temporal knowledge ledger and architecture hardening

- Add a bounded append-only bitemporal fact ledger to TII snapshots (schema v4), separating fact valid time from recorded/known time and preserving explicit correction history across episode resets.
- Migrate legacy canonical fact projections into the durable ledger and keep TII schema v3 snapshots readable.
- Harden symbolic rule-object validation and preserve multiple proof paths, source IDs, and evidence for identical inferred conclusions.
- Add regression tests and architecture-audit documentation; cross-turn semantic reasoning and a unified NPC/Agent/Embodied kernel remain future work pending explicit entity identity and parity contracts.

## Unreleased — Universal Cognitive Benchmark V4.3 protocol corrections

- Replace feedback labels with a staged evaluator-authored feedback lifecycle, verified persistence through Agent Brain, runtime recreation, and separate near/far transfer scoring.
- Add persistent host-declared active goals to Agent Brain, separate from transient turn goals, and expose them as untrusted model context after runtime restart.
- Interleave long-horizon project goals and constraint updates with unrelated work before runtime recreation.
- Make synthetic tool lookup return the fixture value and require a successful lookup plus exact returned-value matching before verification.
- Derive conservative paired-run request/token ceilings before provider construction; reject undersized budgets before any provider call.
- Extend offline exports and response scoring for staged protocol metadata without exporting expected-answer fields.
- Align the README release heading with canonical v2.0.0 metadata so the release-consistency check can validate it.
- Keep the benchmark classified as development-only; no live model calls or confirmatory claims are authorized by these changes.

## Unreleased — Paused website deployment

- Disable automatic marketing-site deployment while no website is available to publish.
- Keep the workflow manually dispatchable, but make it a safe no-op with an explanatory message until a website deployment is intentionally restored.


## Unreleased — GitHub Actions efficiency and PR-safe execution

- Add PR-only concurrency cancellation so newer commits supersede older runs without cancelling main-branch, push, or manually dispatched workflows.
- Add manual workflow dispatch entry points for maintenance and validation workflows that previously lacked them.
- Scope native cross-platform, QMS-METHQAL, Agent Brain V4, CIM, discovery, mobile-web, and robotics workloads to relevant changed files using in-workflow gates. Remove workflow-level pull-request path filters so each workflow still creates a check; unrelated jobs are skipped successfully instead of leaving missing required checks pending.
- Keep BURHAN CI active on every pull request and preserve all existing test jobs and compatibility matrix coverage.

## Unreleased — Unity demo runtime acceptance baseline

- Record owner-confirmed Unity Editor acceptance after PR #209: the demo project opened and ran without Console errors, three NPCs spawned and acted, the Quaternion warning was absent, and the simulation stopped after all NPC objectives were reached.
- Classify the demonstrated Unity demo configuration as working; keep native-plugin and exported-player qualification scoped to each advertised target rather than repeating the already accepted demo run.


## Unreleased — Unity demo completion lifecycle

- Stop the managed grid simulation after every spawned NPC has reached its goal; prevent subsequent Update and manual StepSimulation calls from advancing the completed episode.
- Expose a SimulationCompleted state and emit a completion log with the final completed step.
- NPCs that are exhausted or otherwise inactive do not count as having completed their objectives.


## Unreleased — Unity demo camera rotation normalization

- Normalize the serialized Main Camera quaternion in the SentienceDemo scene to remove a non-unit rotation value; no runtime NPC logic or test utilities changed. Unity Editor verification remains required after pulling the update.

## Unreleased — Unity commercial customer archive

- Define the additional commercial customer grant for the Unity-managed package components and document the separate MIT status of the Linux and Windows native runtime libraries.
- Preserve the original licenses for the Python/native core and third-party components; add a bounded third-party license inventory.
- Build the Unity customer ZIP from CI with both demo projects, quick-start and licensing files, a file manifest, and SHA-256 checksums; explicitly disclose that Unity PlayMode and Windows Player have not yet been manually validated.
- Keep the generated archive as a CI artifact only; do not publish it to itch.io until Unity 2021.3.45f1 Windows Editor/PlayMode and Windows Player behavior are manually verified.

- Fix initial pet-name fact extraction so trailing Arabic/English negated contrast clauses are not stored as part of the canonical name; add regression coverage.

## Unreleased — Unity frozen-NPC runtime diagnostics and boundary repair
- Wire both Unity demo scene controllers explicitly; add stable script GUID metadata so the scenes do not depend on runtime bootstrap discovery alone.
- Add the SentienceDemo scene GUID and include that scene in EditorBuildSettings so Windows Player builds have a configured startup scene.
- Guard `SentienceAgent` tile classification and execution against null Inspector tile references; an unassigned `wallTile` no longer turns every empty Tilemap cell into a wall.
- Warn when existing-NPC Inspector references omit the goal transform, obstacle layer mask, or bridge feedback target.
- Restore an explicit one-cell wall perimeter in the 15x15 NavMesh demo observations so the finite world boundary is represented consistently with the host's strict bounds guard.
- Log runtime NavMesh build/spawn status, every NPC action/goal/target, each rejection reason, and the boolean result of NavMeshAgent.SetDestination.
- Add bounded no-progress/total-timeout handling to the existing-NPC NavMesh executor so off-mesh agents and indefinitely pending/stalled paths cannot leave decisions unresolved.
- Make native DLL loaded versus native-unavailable behavior explicit; clarify that PR #198's managed configuration is not a managed movement/brain fallback.
- Add six-spawn boundary regressions and retain the PlayMode physical-movement test; Unity 2021.3.45f1 Windows PlayMode and Player validation remain release blockers.

## Unreleased — Unity existing-NPC native-unavailable fallback
- Build the default adapter budget entirely in managed C#; Awake no longer calls the native default-config export before TryCreate probes library availability.
- Extend the portable fallback check to assert the managed defaults and verify TryCreate reports a missing native library without creating a handle.
- This does not replace Unity Editor PlayMode validation on each supported platform.

## Unreleased — QMS-METHQAL boolean input validation

## [Unreleased]

### Fixed
- Reject boolean values in QMS-METHQAL weight matrices and Al-Mizan numeric thresholds instead of silently coercing them to floats.

- Add explicit host-supplied evidence stances so verified agreement and contradiction are distinguished without inferring semantics from quote text.
- Add the stdlib-only BurhanGate facade with deterministic verdicts, optional QMS-METHQAL drift blocking, process-local SHA-256 receipts, reset isolation, tests, demo, and limitations documentation.


- Reject boolean values in QMS-METHQAL deviation and external vectors before numeric conversion; add regression tests for both paths.

## Unreleased — Standalone QMS-METHQAL Mithqal readout

- Expose `S_mithqal` as the Euclidean norm of the updated temporal Mithqal memory, without changing existing `S_rank` or `S_max` equations.
- Add a regression test for the new readout and a deterministic paired multi-seed benchmark covering the four documented synthetic stress regimes.
- Treat benchmark comparisons as exploratory until the suite is executed and its generator/protocol is independently reviewed.

- Add `QMSMethqal` as a standalone deterministic core engine with global `S_rank`, component-dominance `S_max`, and per-instance Mithqal memory.
- Export the engine from `burhan`, add recurrence/temporal-memory/spike/reset/input-validation tests, and document the bounded-input stability scope.
- Refactor the optional Agent Brain tool as a compatibility adapter over the same core implementation, avoiding duplicate QMS dynamics.
- Keep the engine read-only and experimental; dominant-component ranking is not a causal root-cause diagnosis or proof of deception.

## Unreleased — Experimental QMS-METHQAL Agent Brain bridge

- Add an opt-in, stateful, read-only QMS-METHQAL monitor to UniversalAgentBrain with the frozen p recurrence, EWMA Mithqal memory, and three documented readout scores.
- Preserve the existing Agent Brain defaults; require callers to provide standardized deviations and reset state between independent episodes.
- Add recurrence, memory-order, propagation, negative-control, reset, input-validation, and tool-registration tests; wire the tests into CI.
- Treat the integration as experimental; no claim of improved general agent reasoning, calibrated probability, causal diagnosis, or deployment readiness.

## Unreleased — CIM independent-event negative control

- Add a synthetic next-step negative control whose event labels are generated independently from observations using a separate deterministic PRNG stream.
- Compare frozen CIM features with threshold and MLP predictors plus a constant-prevalence AP baseline; report held-out prevalence and paired episode-bootstrap intervals.
- Add explicit protocol and regression tests for stream separation and forward feature/label alignment; results are a leakage/control diagnostic, not real-world validation.

## Unreleased — CIM hidden-topology stress evaluation

- Add a second synthetic stress environment with episode-specific hidden directed topology, heterogeneous local decay, weak noisy precursors, delayed latent impulses, and bounded propagation.
- Add deterministic generator, forward-label isolation, and non-degenerate prevalence regression tests.
- Add a frozen-equation benchmark against the existing threshold and MLP comparators, with held-out episodes and paired bootstrap reporting.
- Run the generator tests and benchmark in CI and retain the JSON report as an artifact; results remain synthetic and exploratory.

## Unreleased — Experimental Huber IRLS discovery fit

- Add an opt-in Huber IRLS fitting mode with MAD-based residual scale and robust-loss model selection; ordinary least squares remains the default.
- Extend the deterministic synthetic contamination benchmark to report OLS and Huber prediction error, holdout validation, and true-term recovery side by side.
- Treat Huber as experimental until the full contamination matrix and regression suite establish its behavior; no universal outlier-resistance claim is made.

## Unreleased — CIM rare-event generator correction

- Replace the high-prevalence stress generator with sparse observable precursors, delayed latent impulses, and one-step downstream load propagation.
- Add deterministic regression checks for event prevalence at all evaluated horizons to prevent degenerate all-positive AP results.
- Keep the CIM equation and parameters frozen; benchmark outcomes remain exploratory.

## Unreleased — CIM experimental reconstruction

- Add signed synchronous CIM reference dynamics, contraction bound and externally reset memory.
- Add unit tests and CI for Python 3.9 and 3.12; empirical validation remains open.

## Unreleased — Expanded Discovery Core contamination coverage

- Add 1% and 20% gross-outlier regimes alongside existing clean, Gaussian-noise, 5%/10% outlier, and combined-corruption cases.
- Report exact recovery of the known cubic term set, false terms selected, and true terms missed to expose model-selection instability separately from prediction error.
- Extend deterministic regression checks for the added regimes and metrics.

## Unreleased — NPC semantic memory conflict capacity

- Bound competing evidence to 32 records per entity/predicate; reject overflow without clearing conflict state or allowing an unsafe winner.
- Validate restored snapshots against the same conflict-capacity limit and add a C# regression check.

## Unreleased — Agent Brain fact-query routing

- Recognize possessive English pet-name questions, including straight and curly apostrophes, plus natural-language forms such as “What did I name my cat?”.
- Add regression coverage for these typed fact-query variants.

## Unreleased — AL-MIZAN claim-bound evidence hardening

- Add optional exact claim binding to evidence assessment; when a target claim is supplied, unbound or differently bound evidence cannot be selected.
- Normalize claim comparison only by whitespace and case, not semantic/fuzzy similarity.
- Reject duplicate evidence identifiers within one assessment so repeated records cannot silently affect ranking.
- Preserve the legacy unbound assessment call for backward compatibility; this remains metadata governance, not source-authenticity or objective-truth verification.

## Unreleased — Discovery Core noise and outlier robustness evaluation

- Record bounded, credential-redacted provider diagnostics in the Cerebras live pilot report so HTTP, quota, transport, and response-parsing failures can be distinguished without exposing secrets.
- Extend redaction coverage to quoted JSON credentials, bearer authorization values, and URL query tokens.

- Add a seeded six-regime stress benchmark covering clean observations, Gaussian noise, gross target outliers, and combined corruption.
- Report clean-function prediction error, observed holdout R², validation rate, and degradation relative to the clean regime.
- Add an optional multi-seed gplearn symbolic-regression comparator on the same deterministic train/holdout partitions, without making it a core dependency.
- Keep claims bounded: synthetic one-dimensional cubic target, fixed corruption models, and a non-budget-matched optional stochastic comparator.

## Unreleased — Active experiment selection benchmark

- Add a seeded synthetic comparison of disagreement-based candidate selection against random and boundary measurement policies.
- Measure one-observation hypothesis classification accuracy across three polynomial model pairs under fixed Gaussian noise.
- Keep the benchmark's scope explicit: supplied hypotheses and synthetic data only; no causal or real-world performance claim.

## Unreleased — Active experiment selection and partition wiring correction

- Wire the content-hash train/holdout partition into the actual discovery execution path; the earlier helper existed but the discovery method still used input-order splitting.
- Add deterministic candidate-experiment ranking by disagreement among competing fitted models, with per-model predictions and finite-input validation.
- Add regressions for order invariance, model compatibility, and selection of a discriminating candidate.
- Scope: disagreement is a heuristic, not calibrated uncertainty, causal identification, experiment execution, or proof of scientific truth.

## Unreleased — Discovery Core numerical stability and validation determinism

- Replace normal-equation least squares with column-scaled, re-orthogonalized modified Gram-Schmidt QR fitting to reduce numerical error on differently scaled predictors.
- Make holdout membership deterministic from canonical row content hashes, independent of input row order.
- Add regressions for row-order invariance, mixed predictor scales, and rank-deficient candidate rejection.
- Scope: improved numerical conditioning and validation reproducibility; this does not establish causal discovery, calibrated uncertainty, robustness to arbitrary noise, or scientific truth.

## Unreleased — BURHAN symbolic law discovery core

- Add a dependency-free, bounded polynomial discovery engine with compact model selection, train/holdout separation, and explicit empirical validation metrics.
- Add synthetic linear, quadratic, and interaction-law regression tests plus a reproducible hidden-law benchmark workflow.
- Document scientific limits: predictive fit is not causal proof or confirmation of a universal scientific law.

## Unreleased — Mobile Cerebras Agent Brain web app

- Add an Arabic-first, mobile-responsive browser interface for the existing BURHAN Agent Brain and Cerebras chat adapter.
- Keep the provider API key on the server and require a configured access password for chat requests.
- Carry a bounded memory snapshot through the user's browser storage to avoid reliance on ephemeral free-host filesystem storage.
- Add a Render Blueprint and deployment instructions; this is a single-user prototype and has not yet completed a live hosted provider test.

## Unreleased — Cerebras Agent Brain interactive integration

- Add a local interactive example that routes Cerebras chat-completions through `OpenAICompatibleChatAdapter` and `UniversalAgentBrain`.
- Persist memory under stable tenant, agent, and user identifiers so the same local user can resume memory after process restart.
- Read `CEREBRAS_API_KEY` from the environment only; document setup, data isolation, and the lexical-retrieval limitation.
- This is a local integration example, not a hosted multi-user service or evidence of a live provider run.

## Unreleased — Unity NPC world-boundary observations

- Expose the finite demo grid's one-cell perimeter as observed wall cells to NPCBrain.
- Prevent frontier exploration and safe-neighbor fallback from selecting out-of-bounds coordinates that cannot be projected onto the NavMesh.
- Preserve unknown-cell exploration inside the playable grid; this does not alter general NPCBrain behavior for unbounded worlds.

## Unreleased — Unity NavMesh target projection diagnostics

- Use each NavMeshAgent's area mask for strict destination projection and the bounded proximity probe.
- On target-projection rejection, expose the requested target, agent position/height, enabled and on-NavMesh state, area mask, triangulation vertex count, and a non-mutating 2m probe result.
- Display NavMesh source count, NavMeshData creation status, and runtime triangulation vertex count in the Unity demo HUD.
- Preserve strict destination rejection; diagnostics do not silently snap targets across obstacles or claim that NPC movement is fixed.
- Unity 2021.3.45f1 Play Mode validation remains required; GitHub CI does not execute the Unity Editor scene.

## Unreleased — Unity NavMesh movement executor state machine

- Extract NPC movement into a reusable executor with explicit Idle, Moving, Arrived, Blocked, and TimedOut states.
- Keep NavMeshAgent as the sole physical transform authority and synchronize logical grid position only from the actual transform after verified arrival.
- Reject replacement movement commands while an existing command is active; support explicit interruption.
- Validate NavMesh attachment, destination sampling, path presence/status, finite remaining distance, physical progress, and bounded execution time.
- Normalize movement failures into the NPCBrain blocked-feedback contract while preserving detailed executor diagnostics.
- Add Unity PlayMode contract tests for reachable physical movement, off-NavMesh rejection, and command lifecycle behavior. These tests require the pinned Unity Editor and are not claimed as executed by GitHub CI.

## Unreleased — Unity NavMesh NPC movement execution recovery

- Ensure the demo-owned NavMeshAgent is configured to execute movement and is not left stopped.
- Track physical progress separately from path validity; reissue stale paths and recover agents detached by runtime NavMesh updates.
- Report destination submission failures and bounded stall recovery rather than treating a complete path as proof of movement.

## Unreleased — Unity NavMesh stationary-agent diagnostics

- Add per-NPC HUD diagnostics for the latest NPCBrain command and target, NavMesh attachment, spawn sampling/Warp result, path status, velocity, and remaining distance.
- Use the diagnostics to distinguish brain-side waiting or missing movement targets from NavMeshAgent placement and path-execution failures.
- Keep the demo on the managed C# runtime path; this change does not qualify the Windows native plugin or claim a verified runtime movement fix.

## Unreleased — latest NPCBrain Unity 3D NavMesh qualification demo

- Add a standalone Unity 2021.3.45f1 NavMesh3D demo that resolves the current C# NPCBrain package directly from the canonical in-repository Unity package path.
- Exercise six independent NPCBrain instances with partial observations, NavMeshAgent host execution, key/door/goal progression, evidence claims, hazards, caches, and a runtime carving obstacle.
- Add Unity Edit Mode coverage for the current NPCBrain API, semantic-memory provenance, and isolated per-NPC belief state.
- Document the managed-runtime validation boundary and explicitly exclude Windows native DLL qualification.

## Unreleased — BURHAN documentation and engine evidence alignment

- Refresh the canonical project status, compatibility matrix, documentation index, product brief, architecture, limitations, production integration guide, and release checklist for the BURHAN v2.0.0 identity.
- Record the owner-provided Unity 2021.3.45f1 15-NPC demo and Godot 4 three-NPC demo as specific runtime demonstrations, not blanket production certification.
- Clarify Unity portable C# versus Unity Editor/Play Mode/exported-player evidence.
- Clarify Godot's documented 2D Node2D/CharacterBody2D bridge and that 3D support is not established.
- Update engine onboarding and existing-NPC tutorials with explicit host-executor, lifecycle, native-loading, fallback, export, and performance qualification requirements.
- Preserve legacy SENTIENCE package/source identifiers where required for compatibility and retain unresolved licensing/provenance boundaries.

## Unreleased — causal pilot report exit status

- Fix the causal-memory pilot's final exit check to read the report's actual per-case `pass` field.
- Return success only when all planned A/B/C/D trials completed and passed, with no failures or NOT_RUN cases.
- Add regression coverage for complete success, failed trials, and incomplete reports.

## Unreleased — causal pilot diagnostics and balanced execution

- Preserve provider exception type, sanitized exception message, and failure stage (http, json_parse, adapter, or grader) in causal memory pilot reports.
- Distinguish completed PASS / FAIL trials from NOT_RUN trials and report actual execution counts and per-arm denominators without converting skipped work into failures.
- Schedule the five distinct A/B/C/D trial blocks in balanced round-robin order so early provider aborts retain coverage across all four arms.
- Add offline regression coverage for balanced scheduling, partial-run accounting, and credential redaction. Live provider execution remains separately gated and capped at 20 requests / 15,000 tokens.

## Unreleased — causal memory A/B/C/D pilot

- Add a bounded four-arm Agent Brain memory evaluation: trusted synthetic fact (A), matched empty-memory abstention control (B), corrected counterfactual trusted fact (C), and provenance-tagged untrusted evidence rejected by AL-MIZAN (D).
- Use five distinct entity/slot pairs and 20 total live trials, with answer keys kept out of model prompts, one provider request per trial, persisted-memory reload, and per-case denominators.
- Add offline integration/scoring tests and a manually authorized Cerebras workflow. D tests provenance-gate behavior; it does not claim autonomous source-authenticity discovery. Live qualification remains pending.

## Unreleased — Unity semantic-memory snapshot persistence contract

- Add versioned, Unity-serializable snapshot DTOs plus `CaptureSnapshot()` / `FromSnapshot()` for the C# `SemanticMemoryStore`.
- Preserve active facts, bounded supersession history, provenance, confidence, conflict state, and competing evidence across host-managed save/reload.
- Reject unsupported versions, malformed records, duplicate keys, and inconsistent conflict metadata rather than silently accepting corrupted state.
- Keep durable file I/O host-owned; the runtime store performs no file or network access. Native C++ ABI and NPC action/planning behavior remain unchanged.
- Extend the portable .NET C# harness with snapshot round-trip, conflict restoration, and invalid-version rejection checks. Unity Editor/Play Mode validation remains separate.

## Unreleased — NPC Brain canonical fact lifecycle parity

- Expose the shared schema-driven canonical fact lifecycle through the Python NPCBrain API: remember, explicitly correct, retrieve by exact entity/slot, query registered slots, and conservatively extract registered facts from text.
- Preserve the active fact registry across Python NPCBrain episode resets and include it in the existing TII checkpoint save/restore path.
- Add NPC regression tests for persistence/reload, episode reset, correction history, conflicting assertions, unknown-slot abstention, and untrusted-source rejection.
- Keep Unity C# SemanticMemoryStore and Native C++ ABI unchanged in the Python parity change; Unity persistence is handled separately by a versioned snapshot contract.

## Unreleased — General canonical fact lifecycle and slot retrieval

- Move canonical field recognition and explicit fact extraction into an extensible `FACT_SCHEMA` registry with `register_fact_schema`; pet and archive fields are registry entries rather than field-specific branches in the lifecycle/query router.
- Add regression coverage proving a newly registered `project::project_name` field can be stored and queried without modifying lifecycle code.


- Generalize canonical fact storage from a pet-name-only record to (entity, slot, value) records with ACTIVE / SUPERSEDED lifecycle, source provenance, timestamps, and retained supersession history.
- Add an exact entity/slot retrieval path for supported canonical questions; canonical matches bypass the generic lexical relevance floor but still pass through AL-MIZAN evidence and provenance checks.
- Preserve the generic conversation-memory lexical fallback and its existing 0.35 threshold unchanged. A recognized but unstored slot abstains instead of falling through to a related canonical fact.
- Add offline regression coverage for long-paraphrased archive-code recall, AL-MIZAN acceptance, fact correction/supersession, unknown-slot negative control, and explicit-source extraction.
- Preserve the existing pet-name storage key and legacy records for backward compatibility. No Native C++ ABI changes.

## Unreleased — Agent Brain V4 retrieval diagnostics

- Add a read-only offline snapshot diagnostic reporting storage-file existence, expected-value presence, ranked retrieval candidates, lexical/semantic scores, and per-candidate gate decisions/reasons. The diagnostic uses a no-op model and does not alter memory, thresholds, retrieval behavior, or call a provider.
- Add deterministic tests for present and missing snapshots. The previous live pilot's temporary snapshot was not retained, so this tool cannot retroactively inspect that deleted state; a preserved or reconstructed offline snapshot is required.

## Unreleased — Agent Brain V4 offline evaluation core

- Preserve both exact/short and long/paraphrased persistence queries (five each); report them as separate strata rather than shortening away a retrieval weakness. Failures in the paraphrased stratum remain benchmark findings relevant to open Issue #80.
- Label fake-adapter validation explicitly as an offline smoke/wiring check, not scientific evidence of live model quality or prompt-injection resistance.
- Add hard total HTTP-request and conservative token-reservation budgets split equally between Agent Brain and raw-model conditions, per-request output caps, zero provider retries in V4 live mode, and immediate stop/denominator-preserving not-run rows after provider/network/quota errors.
- Record paired fairness controls: one shared model adapter/model ID, temperature, output cap, tool fixtures, and global budget for both conditions. No live provider run is claimed.
- Add a paired V4 live runner for Agent Brain versus raw-model control, including staged memory writes, unrelated turns, fresh-instance recall, deterministic tool handlers, provider usage capture, failure-preserving denominators, and an explicit `--confirm-live-run` gate. Its tests use fake adapters and make no provider calls.
- Harden V4 model-visible tool metadata so expected verification codes remain evaluator-only; add bidirectional Arabic/English retrieval cases and varied constrained-reasoning tasks.
- Add deterministic generation of 60 synthetic scenarios across six evaluation dimensions, with evaluator-only answer keys and separate memory setup/recall stages.
- Add offline prompt export and response scoring, including ordered tool-event checks, critical-failure markers, and explicit missing-response accounting.
- Add credential-free CI validation. This is an offline harness only; live model execution and comparative qualification remain pending.
- Add a stratified two-case live pilot selecting one exact/short and one long/paraphrased persistence query; mark partial runs as diagnostic probes and prohibit population-wide/statistical superiority claims.

## v2.0.0 — BURHAN identity migration (GitHub source release published 2026-12-18)

- Adopt **BURHAN — The Evidence Kernel** as the public project and Python distribution identity.
- Move the import package from `sentience` to `burhan`; no legacy `sentience` import shim is provided.
- Update Python examples, Truth Verifier regression imports, build scripts, and CI paths to use the renamed package.
- Preserve domain component names and native ABI identifiers where compatibility requires them, including NPCBrain, AgentBrain, and Covenant ABI.
- The GitHub source release is published. This does not imply PyPI publication, production certification, or completion of the separately tracked integration and rights-qualification gates.
## Unreleased — Agent Brain provider response normalization

- Normalize OpenAI-compatible native `tool_calls` and legacy `function_call` response envelopes when message text content is absent.
- Add regression coverage for native and legacy tool-call response shapes.
- Preserve explicit failure for responses containing neither text nor a usable tool call.

**Limitations:** Historical Cerebras schema failures have not yet been tied to these exact response shapes. The Agent Brain T03 empty-arguments issue remains under investigation; no live provider requests were made.

## Unreleased — Agent Brain v3 benchmark reliability fixes

- Include the exact required JSON arguments in each tool-use benchmark tool description, shared by the Agent Brain and raw-model conditions.
- Retry one empty provider completion once under the same bounded policy for both benchmark conditions; persistent empty responses remain recorded as failures.
- Add regression tests for the explicit tool contract and bounded retry behavior.

**Limitations:** The retry may issue one additional provider request when an empty completion occurs. It does not retry unrelated provider errors and does not remove failed trials from the denominator.

## Unreleased — Agent Brain v3 benchmark infrastructure

- Add a frozen 30-task paired evaluation dataset covering persistent memory, deterministic tool use, and self-contained reasoning.
- Add a live runner with isolated per-task stores, three repetitions by default, seeded ordering, per-task outcomes, and paired comparisons.
- Extend the OpenAI-compatible adapter to retain provider response metadata (response model identifier, usage, finish reason, request ID) where returned, while preserving its text-only callable contract.
- Add a manually dispatched Cerebras workflow gated by explicit live-run confirmation. No live v3 benchmark is claimed by this change.
- Report provider tokens and model identity only when returned; do not infer cost or server-confirmed model identity from requested settings.

**Limitations:** The 30 tasks are a fixed benchmark sample; repetitions are clustered within tasks and do not create independent task designs. The runner does not establish broad reasoning improvement, deception resistance, production readiness, or commercial value.

## v1.7.0 — Provenance-aware Runtime + Truth Verifier (synthetic validation; Week 6 pending)

- Add the shared `TruthVerifier` contract with `TRUE`, `FALSE`, and `UNKNOWN` verdicts, typed claims, and explicit evidence bundles.
- Add NPC (`cell_state`), Agent (`file_content`), and Robot (`cell_state` / `obstacle_present`) adapters. The verifier is opt-in and evaluates only the evidence supplied to it.
- Preserve fail-closed handling for insufficient confidence, missing or unsupported evidence, and ambiguous sequence ties according to each adapter's documented policy.
- Add the frozen Al-Mudarra'a synthetic adversarial evaluation: 400/400 exact expected-verdict matches and 7/7 scored subcases passing their predeclared gates; post-fix timing_attack.C returned UNKNOWN in 8/8 cases.
- Preserve the 30-case human review result (30/30 agreement with one reviewer's judgments); 370/400 cases were not human-reviewed.

**Limitations:** These results establish conformance on the frozen synthetic cases, not production accuracy or independent real-world truth. The 0.75 confidence floor is not a generally calibrated probability. Source authenticity and source reliability are not established by semantic verification. Week 6 runtime shadow evaluation and live GPT acceptance remain pending; live GPT CI was skipped because credentials were not configured.

## Unreleased

- Document the approved Discovery-first Truth Verifier contract: calibrated domain thresholds, independent reference labels for Comparison evaluation, and the conditional trust boundary of adapter-supplied EvidenceBundles; implementation remains a later phase.

- Add a report-only Provenance Shadow evaluation with 30 deterministic contract cases each for NPC and Agent, including valid, compromised-ancestor, unknown-ancestor, and broken-reference scenarios; publish its JSON report as a CI artifact.

- Run the deterministic embodied, ground-robot, and Agent Brain offline research-validation suites automatically on pull requests targeting `main`; keep optional MuJoCo and TestPyPI checks limited to manual dispatch.

- Add a frozen 30-seed Ambiguous Corridor pilot with partial observability, conservative A* frontier baseline, hidden source-reliability regimes, paired seed outputs, and predeclared failure-step handling. Source-only claims remain frontier evidence but never become traversable; source-calibration changes invalidate cached route rankings.
- Refine the corridor regression fixture to assert the observed route-choice difference rather than assuming a specific heap tie-break, and place the hidden hazard marker adjacent to an initially visible free approach cell.

- Separate source-trust calibration from trust-based route-risk ranking with a third native configuration flag; source-only claims remain non-traversable even at high trust. Add a deterministic corridor regression test proving trust can alter route ranking without changing the unknown-cell safety invariant.

- Robotics benchmark v1.1 work in progress: fail-closed handling for unknown/forgotten/low-confidence cells, a sparse non-consolidated obstacle cache with fail-closed capacity latch, independent map-memory and source-trust ablation flags, and a spoofed occupancy evaluation protocol with a D* Lite + Simple Trust baseline. Not yet qualified for merge or release.


- Add a preregistered, reproducible warehouse-grid robotics benchmark with A*, Dijkstra, D* Lite, native SENTIENCE comparison, paired seeds, raw JSONL, environment provenance, and explicit simulation-only limitations. Initial evaluation exposes dynamic-map failures and rejected moves; no superiority claim is made. Memory-only and Beta-Trust-only ablations remain blocked until isolated controls exist.


- Record the adopted commercial/product decisions: Unity's future MIT direction is conditional on verified rights and legal review; keep NPC Brain primary, Agent Brain preview, package products separately, scope services and support per engagement, and retain all release/provenance/SBOM gates.

- Refuse Unity package assembly when a tracked native plug-in is not replaced by an explicit fresh build artifact; add regression coverage for stale-binary rejection.
- Generate SPDX JSON inventory artifacts for the repository source tree and Unity package; document that optional transitive dependencies and license clearance remain separate review gates.
- Attach future Linux/Windows native build provenance (source commit, toolchain metadata, SHA-256, and ELF build ID where available) to CI artifacts; the historical checked-in Linux binary remains unprovenanced.
- Correct the commercial technical audit to distinguish the historical checked-in Linux binary from newly built CI package artifacts and record unresolved dependency, licensing, and release-channel evidence.

- Adopt the open-source + paid-services model; clarify the MIT/non-exclusive code boundary and prohibit paid proprietary software releases under the current decision.
- Align the commercial plan, rights audit, NPC Brain services offer, README, package description, and release manifest with the adopted model.
- Record Unity Editor/Play Mode completion as project-owner-reported, not independently audited CI evidence; built-player/platform qualification remains separate.
- Reduce redundant GitHub Actions work through concurrency cancellation and avoid duplicate feature-branch push and pull-request CI.
- Run native Linux/Windows build and package validation on pushes and pull requests targeting `main`.
- Correct the rights audit to reflect root MIT and Python package metadata separately from the Unity package's proprietary notice.
- Document outstanding chain-of-title, historical-license, native-binary provenance, SBOM, clean-machine validation, and legal-review gates.
- No product code, license grant, source header, or commercial release artifact is changed by the documentation update.
- Do not describe the entire public repository or Python distribution as closed-source, and do not treat this change as authorization for paid commercial distribution.

## Unreleased — first-user quickstart and package validation
- Add a dependency-free three-check local quickstart for deception feedback, temporal memory, and decision auditing.
- Add a Git-installable Python package preview and align release metadata to v1.5.2.
- Keep the release in validation until the full Python matrix and first-user workflow pass.

## Unreleased — source-trust drift detection and Spy diagnostic
- Add a domain-local consecutive-contradiction detector to the existing Beta source-trust model.
- After five consecutive verified contradictions following a posterior peak above 0.60, reset only that claim domain to alpha=0.1 and beta=5.0 while retaining cumulative observation count.
- Add deterministic tests for drift detection, four-observation recovery, and non-triggering short contradiction runs.
- Add a 100-seed Spy calibration and per-source state-trace workflow using the production trust path and NPCBrain decision selector.
- Keep the existing 0.45 decision threshold and Beta decay=0.85 unchanged.

## Unreleased — Consolidated humanoid simulation CI coverage
- Run the daily-life simulation regression suite whenever its test module is present, including the consolidated ground-robot PR.
- Run the optional MuJoCo physics suite on Python 3.12 whenever its test module is present, rather than relying on a historical PR number.

## Unreleased — Optional 3-D humanoid physics sandbox
- Add an optional MuJoCo-backed 3-D articulated-body scene with gravity, floor contact geometry, and a bounded fixed-step simulation API.
- Keep MuJoCo outside the dependency-free core through a dedicated `physics3d` extra; add finite-state, contact, bounded-step, and same-build replay checks.
- Explicitly scope validation to a simplified offline rigid-body sandbox; do not claim walking autonomy, calibrated biomechanics, hardware support, or human-robot safety.

## Unreleased — Humanoid Daily-Life Simulation v1
- Add an offline multi-room household task simulator with a 16-landmark humanoid kinematic proxy, moving simulated people, furniture, object pickup/place, and deterministic daily schedules.
- Add fail-closed host checks for stale perception, energy reserve, balance margin, room boundaries, furniture clearance, and human personal space.
- Add task lifecycle, replay digest, path/time metrics, and regression coverage.
- Explicitly classify the model as a 2-D task/kinematic proxy, not a validated 3-D humanoid physics model or real-world safety demonstration.

## Unreleased — Continuous Ground Robot Simulation v1
- Add a deterministic fixed-step 2-D differential-drive host simulator with bounded wheel dynamics, circular footprint collision checks, moving obstacles, and ray-cast LiDAR.
- Add explicit host safety gates for stale sensor frames, degraded LiDAR coverage, near obstacles, and battery reserve; expose observations through the Universal Embodied Adapter.
- Add stable state digests, deterministic replay, and long-run regression coverage.
- Explicitly classify the model as a simplified software simulator, not validated physical dynamics, real-world navigation, or safety certification.

## Unreleased — Universal Embodied Adapter v1
- Add a transport-neutral, bounded Observe/Decide/Feedback contract for simulated embodied agents; keep host validation and all actuation outside SENTIENCE.
- Add lifecycle, sequence, immediate stale-decision invalidation, immutable-payload, bounded-feedback, and payload-validation regression tests plus the adapter contract document.
- Add a deterministic offline grid-world host simulator with strict intent validation, obstacle/bounds rejection, replayable traces, and CI coverage.

## Unreleased — Bounded NPC semantic fact history
- Preserve prior evidence and source provenance when stronger observations replace a different value or corroborate the same value; distinguish corroborating history from superseded claims, and record successor source and step for superseded claims.
- Bound retained superseded history per entity/predicate while preserving the existing deterministic authority ordering and abstention on equal-authority independent conflicts.
- Add Unity EditMode regression coverage plus a standalone .NET harness that compiles and exercises the production C# store in CI; keep the native C ABI and Agent Brain memory lifecycle unchanged.

## Unreleased — Explicit bilingual fact-correction patterns
- Recognize additional subject-bound Arabic and English corrections for the existing pet-name fact lifecycle, including negated-old-value/replacement forms and explicit correct-name forms.
- Reject bare, subject-ambiguous correction phrases rather than silently changing the canonical value.
- Add regressions proving corrected values supersede prior evidence while preserving the prior value in history.

## Unreleased — Optional local multilingual embeddings for SENTIENCE chat
- Wire an optional sentence-transformers embedding callback into the local chat app using an existing local model directory.
- Load the encoder lazily with local-only resolution; never download model weights or require the optional package for the default lexical path.
- Preserve lexical fallback and diagnostics when the local model directory, package, or encoder is unavailable; add focused configuration and lazy-loading tests.

## Unreleased — Semantic claim-evidence verdicts and evaluation draft
- Add a strict four-verdict semantic relation contract (SUPPORTS, CONTRADICTS, UNRELATED, INSUFFICIENT) behind the existing claim-level evidence gate.
- Permit accepted only for SUPPORTS after AL-MIZAN metadata checks; reject CONTRADICTS/UNRELATED, return uncertain for INSUFFICIENT, and fail closed on missing or invalid checker output.
- Add an optional OpenAI-compatible LLM semantic-checker adapter that treats quotes as untrusted data and does not claim source authenticity or objective truth verification.
- Add a balanced 100-case bilingual evaluation draft (25 per verdict), structural regression tests, a runner gated on independent human review, and a review protocol; labels are pending and are not benchmark results.

## Unreleased — Explicit capability limit for claim verification
- Return `capability_limited` rather than `accepted` when evidence passes metadata checks but no semantic entailment checker is available.
- Add a regression case for a lexically similar quote that does not support the claim.
- Document that metadata acceptance is not semantic or factual verification.

## Unreleased — Claim verification MVP
- Add a fail-closed `verify(claim, evidence)` API that rejects claims without current, independently host-verified evidence bound to the exact claim.
- Preserve AL-MIZAN's existing evidence assessment API; add focused tests for missing/mismatched, unverified, superseded, low-confidence, and conflicting evidence.
- Document the trust boundary: the gate does not independently retrieve sources, prove authenticity, or establish objective truth.

## Unreleased — SENTIENCE for GPT local prototype
- Add a local-only chat UI that wraps an OpenAI-compatible language model with the existing UniversalAgentBrain and persistent TII memory.
- Add server-side provider selection for OpenRouter, Gemini's OpenAI-compatible endpoint, OpenAI, and a generic compatible endpoint; credentials remain in process environment and are never shipped to the browser.
- Isolate persisted memory by random browser session ID, expose memory-retrieval diagnostics, disable agent tools in the first prototype, and bind the HTTP server to localhost only.
- Add provider configuration tests, a four-case live acceptance harness, and a PR-specific OpenRouter acceptance gate for acknowledgement, restart persistence, session isolation, and Arabic-to-English recall.

## Unreleased — Isolated Godot GDExtension CI
- Move Godot GDExtension builds into a dedicated workflow scheduled weekly and manually dispatchable, with pull-request runs limited to Godot/native-core changes.
- Give the Godot build step a 30-minute timeout and serialize CMake compilation to reduce runner memory pressure; keep native-core and Unity checks in the regular cross-platform workflow.

## Unreleased — Canonical fact authority and versioned TII evidence
- Make FactLifecycle the sole authority for current fact values; retain each accepted version as a distinct TII evidence node.
- Mark superseded evidence nodes with successor IDs while preserving their original values and provenance; exclude historical fact nodes from current recall by exact evidence-node identity.
- Bind canonical recall candidate IDs to their exact TII evidence-node IDs so AL-MIZAN can resolve provenance and evaluate the supporting evidence.
- Add reverse-correction, old-node preservation, and latest-value-only recall regression tests.

## Unreleased — Conservative Agent Brain fact lifecycle
- Add provenance-aware storage for explicit user-authored cat-name facts, including confidence, timestamps, correction type, and superseded-value history.
- Integrate conservative Arabic/English extraction before memory recall; contrast/negation is not treated as a correction, and model output is never promoted to user facts.
- Add focused tests for Arabic negation, explicit corrections, conflicting assertions, persistence, recall, and instance isolation.
- Scope this initial implementation to a narrow pet-name fact key; no embedding or general semantic-retrieval capability is claimed.

## Unreleased — Windows and macOS native builds
- Add a CMake build for the native core (`sentience/core/native/CMakeLists.txt`) producing `sentience_core.dll` (Windows, static MSVC runtime), `libsentience_core.dylib` (macOS, universal arm64 + x86_64) and `libsentience_core.so` (Linux), exporting only the 19 C ABI functions. The Makefile stays the Linux/GCC path for `make test`.
- Make the C ABI consumer test portable to Windows (Win32 threads in place of pthreads) and include `<functional>`/`<cstdlib>` explicitly in the core for MSVC and libc++.
- Add the `Native core cross-platform builds` workflow: builds and tests the core on Ubuntu, Windows and macOS (C consumer test plus Python ctypes tests against each build), assembles a Unity package tarball with all three CI-built libraries, and builds the Godot GDExtension on each platform.
- Add `.meta` files for every Unity package asset, per-platform PluginImporter settings for the Linux, Windows and macOS libraries, and `scripts/unity_package.py` to check metas and assemble the package. Without metas Unity ignores package files installed from a git URL or tarball.
- Godot GDExtension: fix the initializer signatures and missing `GDE_EXPORT` include so it compiles against godot-cpp 4.3, default the platform suffix to the host, add macOS entries to `sentience_native.gdextension`, and keep Visual Studio/Xcode builds out of per-config subfolders.
- Add `httpx` and `scipy` to the `dev` extra so `pip install -e ".[dev]"` (used by the release workflow) runs the full test suite.
- Still open (not code changes): the proprietary core remains public in this repository and its history, and the rights/provenance audit (including the committed Linux binary) is unresolved.

## Unreleased — Enterprise evaluation packaging and rights audit
- Add a preliminary IP/license inventory with explicit ownership, binary-provenance, dependency, historical-distribution, and legal-review release blockers.
- Remove superseded archive pages, the transient audit log, and the obsolete draft commercial-license file from the working tree while preserving Git history; exclude historical/generated result artifacts from release packaging.
- Record that the private-core/public-SDK split remains a release blocker because proprietary source is still present in the public repository and its history.
- Add a five-minute local evaluator covering deception filtering, TII temporal history, and decision/execution audit records.
- Add `make release-eval` to compile the native C++17 library and create a manifest-backed public evaluation bundle; explicitly classify the bundle as Python-source evaluation material, not a binary-only commercial SDK.

## Unreleased — Full-world adversarial NPC scenario gate
- Add a deterministic mutable-world integration simulation covering conflicting witnesses, direct evidence correction, resource/cache priority, costly hazards, and a mid-episode navigation blockage.
- Run four fixed seeds and require goal completion, cache collection, zero hazard damage/collisions, resolved claims, and reproducible semantic traces.
- Explicitly scope the result to the Python NPCBrain and synthetic grid-world harness; it is not Unity runtime evidence or a commercial competitor benchmark.

## Unreleased — Maximum adversarial evidence stress gate
- Add deterministic 20,000-operation hostile evidence fuzzing with per-operation boundedness and trust invariants.
- Add duplicate-claim flooding, 4,096-claim eviction/expiry, exact replay, and 2,000-cell update-budget stress regressions.
- Add 32 interleaved NPCBrain instances × 256 ticks (8,192 total steps) to stress per-agent isolation under false reports, direct corrections, and blocked-motion pressure.
- Scope the gate to deterministic cognitive-core stress; do not present it as full game-level or competitor superiority evidence.

## Unreleased — TII Schema v3 logical time
- Replace wall-clock-dependent TII memory eviction and Agent Brain retrieval decay with persisted logical tick and sequence metadata.
- Require an explicit positive `ticks_per_game_day` for TIIEngine and NPCBrain; advance the NPC clock exactly once per `step()` or `step_cached_fast()` call.
- Introduce TII `schema_version=3` and NPCBrain `state_version=3`; reject v1/v2 snapshots rather than silently converting incompatible Unix timestamps.
- Keep Agent Brain Preview outside SR-2, with a documented 86400-ticks-per-game-day default and real-time approval timeouts.

## Unreleased — SENTIENCE SR-2 checkpoint continuation gate
- Add a SENTIENCE-only test for JSON checkpoint restoration into a fresh NPCBrain followed by an identical continuation suffix; compare serialized cognitive state and runtime subsystems without normalizing behavioral fields.
- Keep Thespis and Ghost SR-2 blocked until SENTIENCE passes this gate.

## Unreleased — Comparative benchmark guard positive validation\n- Add a live loopback mock-Ollama/httpx positive test proving Python network guard rejection; extend strace auditing to openat and execve, rejecting common model-weight files and child execs.\n\n## Unreleased\n- Hardened comparative benchmark offline isolation against localhost listeners, raw network syscalls, and local model runtimes; added mandatory model-call assertions and pre-registered liar-behavior criteria.\n\n## Unreleased — Head-to-head scope and offline audit hardening
- Reclassify Ghost / GhoCentric CMI as an epistemic state layer, not a standalone NPC decision engine; host-score action selection is reported only as protocol-level replay.
- Expand the comparison to eight measurement dimensions, with State Replay split into SR-1 sequence replay and SR-2 restore-and-continue, yielding nine separately reported results.
- Add latency, memory footprint, scalability, and Unity integration-time definitions with explicit non-comparable and out-of-scope handling.
- Extend offline guards to block subprocess creation and process replacement APIs; run CI under a Linux network namespace with strace auditing and a ctypes/libc syscall-detection self-test.
- Keep competitor adapters and head-to-head experiments out of scope until the protocol and CI foundation are validated.

## Unreleased — Three-engine head-to-head foundation
- Document a neutral field mapping and measurement-availability audit for SENTIENCE, Thespis, and GhoCentric CMI; explicitly mark non-equivalent fields out of scope.
- Define separate Liar-behavior, state-replay, decision-replay, and cross-platform-parity report rows, with Ghost host-score action replay labelled separately from native NPC decision quality.
- Add a fail-closed Python socket/DNS guard and regression tests so swallowed network exceptions still fail an offline benchmark.

## Unreleased — Agent Brain focused validation

- Make the default `make test` target run the Agent Brain-focused suite only.
- Preserve the full legacy Python and native/NPC validation behind the explicit `make test-npc-all` target.
- Remove NPC/game-scale and head-to-head adapter checks from the default Agent Brain CI path; retain package build and release-install checks.


## Unreleased — Agent Brain V4 audit hardening
- Preserve strict exact-match scoring while adding conservative normalized matching with explicit rejection reasons for negation and conflicting codes.
- Reconcile per-request token reservations only when provider usage is available; failed and unmetered calls are not refunded.
- Record request-attempt states and synthetic retrieved-memory diagnostics in benchmark reports.
- Add offline regression tests for scoring, budget reconciliation, and attempt auditing.


## Unreleased — Cerebras response diagnostics

- Classify empty provider responses as `truncated_by_length`, `refusal`, `empty_response`, or `malformed_payload` instead of collapsing them into a generic adapter error.
- Persist sanitized response metadata (finish reason, message keys, token usage, and reasoning/refusal presence) without storing reasoning text or raw provider payloads.
- Raise the causal-memory pilot per-request output cap to 512 tokens while retaining the 15,000-token total budget and 20-request hard cap.
- Add offline regression coverage for response classification and audit metadata.


## Unreleased — Discovery Core live Cerebras interpretation pilot

- Add a bounded, manually triggered Cerebras evaluation comparing model-only judgments with judgments assisted by Discovery Core's structured expression and untouched holdout metrics.
- Evaluate six deterministic synthetic noise/outlier regimes using hidden clean-function and holdout scoring; report accuracy, paired outcomes, causal overclaims, latency, and provider usage.
- Cap the pilot at 12 provider requests, 15,000 conservatively reserved tokens, and 160 output tokens per request; keep API credentials in Actions secrets.
- Add offline fake-adapter tests while explicitly distinguishing harness validation from live-model quality evidence.

## Unreleased — Agent Brain to NPC Brain canonical fact handoff contract

- Add public-API integration tests for host-mediated transfer of explicit, user-authored canonical facts from UniversalAgentBrain to NPCBrain.
- Verify NPC exact-slot retrieval, correction/supersession history, and fact persistence across episode reset.
- Verify model-generated responses are not promoted into NPC canonical facts.
- Scope: validates the host-side handoff contract only; it does not add automatic synchronization or establish Unity/game runtime integration.


## Unreleased — Knowledge-to-Consequence Architecture

- Add a bounded, durable TII decision lifecycle journal in snapshot schema v5, with explicit proposal, approval, authorization, execution, outcome, and evaluation transitions.
- Connect Universal Agent tool proposals and approvals to the decision journal; persist in-flight execution before side effects and preserve ambiguous crash states for host reconciliation.
- Extend decision records with lifecycle and authorization projections, affected-party identifiers, predicted outcomes, and revision links.
- Add exact structured-property retrieval as a ranking signal while preserving provenance and AL-MIZAN gates.
- Route the verified-feedback transfer probe through the production host-verifier API and add restart-transfer regression coverage.

## Unreleased — Experimental BURHAN Memory MCP adapter

- Add an isolated, stdio-based MCP server adapter under `integrations/burhan-mcp/` for the Portable Memory SDK, including recall, remember, correction, history, assessment, untrusted ingestion, context compaction, and audit tools.
- Keep writes disabled by default and require the host operator to enable them explicitly; document that the MCP host is responsible for user approval of write operations.
- Add clean-install and separate-process stdio acceptance coverage for tool discovery, memory lifecycle, persistence across restart, and disabled-write behavior.
- Mark the integration as experimental: it has not yet been tested with a real MCP client application. The automated stdio tests validate the protocol subprocess path, not application-level compatibility.
- Retain the adapter-only compaction safeguard for Issue #254; the underlying SDK compaction defect remains open and is not fixed by this integration.

## Unreleased — KAE signed-evidence MCP integration hardening

- Add a local Ed25519 signed-manifest verifier for MCP evidence admission, separating source authentication and content integrity from claim truth.
- Reject untrusted, invalid-signature, or content-mismatched submissions before they enter KAE; rejected submissions do not reserve evidence identifiers.
- Require configured durable KAE storage for signed-evidence admission, serialize in-process ledger access, persist atomically, and roll back in-memory admission if persistence fails.
- Correct MCP context-compaction query forwarding and document single-writer, restart-verification, and raw-evidence-retention limits.
- Add focused verifier, persistence-failure, rejection/retry, and service regression tests.

## 2026-12-27 — Unified Kernel Acceptance Audit

- Preserved the verbatim Gemini cross-language probe and prompt in the E2E report.
- Added a canonical SHA-256 report digest and a readable per-layer audit transcript.
- Recorded the six-scenario adversarial acceptance run and UDT replay results.
- The clean-control scenario uses a synthetic semantic-parser fixture; all actions are simulated locally.
- This is an integration acceptance result, not evidence of clinical or production readiness.

## Unreleased — Live HTTPS checkpoint integration test

- Add a real local TLS integration test that exercises the HTTPS client against the SQLite checkpoint service over a socket, including publish, load, idempotent retry, CAS conflict, and hostname verification.
- Use an ephemeral test certificate trusted only by the test process; retain normal client certificate-chain and hostname validation.
