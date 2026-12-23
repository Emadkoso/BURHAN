# BURHAN First-Wave Launch Kit — Drafts

This file contains publication-ready drafts and a recording plan. These are **draft assets**: no post has been submitted to Hacker News, X, LinkedIn, Reddit, or any other external platform.

## Show HN

**Suggested title**

Show HN: BURHAN — an evidence-aware memory and signed-provenance layer for AI agents

**Post body**

I’m building BURHAN, a model-independent memory and evidence layer exposed through an MCP adapter.

The engineering focus is narrow: keep untrusted input from becoming accepted memory, prevent callers from asserting their own trust metadata, verify signed evidence against operator-configured Ed25519 public keys, and preserve opposing evidence as an explicit `CONFLICT` rather than silently choosing a winner.

I’ve published a small local challenge with three executable tests:

- untrusted input is not promoted into canonical memory;
- client-supplied trust and public-key fields are rejected;
- two trusted issuers can submit opposing signed evidence for the same claim and KAE reports `CONFLICT`.

Challenge: https://github.com/Emadkoso/BURHAN/blob/launch/three-minute-challenge-2026-12-23/docs/community/THREE_MINUTE_EVIDENCE_CHALLENGE.md

Verified engineering record: https://github.com/Emadkoso/BURHAN/blob/main/docs/ACHIEVEMENTS_2026-12-23.md

The last recorded local MCP adapter suite result is 23 passed. The corresponding GitHub Actions run was not fully green; the report separates successful jobs from the release-consistency gate failure. The remote HTTP adapter is currently documented as single-tenant, so I am not presenting it as a public multi-user sandbox.

I’d value adversarial review of the test assumptions, trust boundary, and failure modes. If you find a counterexample, please include the exact commit, command, and reproducible output.

## LinkedIn / X short post

BURHAN is an evidence-aware memory layer for AI agents, exposed through MCP.

The challenge is practical: try to promote untrusted input, inject your own trust metadata, or submit conflicting signed evidence. The local tests cover rejection, Ed25519 verification, and explicit `CONFLICT` handling.

Three-minute challenge: https://github.com/Emadkoso/BURHAN/blob/launch/three-minute-challenge-2026-12-23/docs/community/THREE_MINUTE_EVIDENCE_CHALLENGE.md

Evidence and limitations: https://github.com/Emadkoso/BURHAN/blob/main/docs/ACHIEVEMENTS_2026-12-23.md

The current remote service is single-tenant; a multi-user sandbox is not being offered until isolation is independently tested.

## Three-line engineer outreach

I’m building BURHAN, an MCP-connected memory/evidence layer with untrusted-input rejection, operator-configured Ed25519 verification, and explicit conflict states.  
I’ve published a short, reproducible challenge with three local tests and the exact evidence/limitations: [challenge link].  
Would you be willing to review the trust boundary and try to break the tests? I’m looking for technical criticism, not endorsements.

Personalize the first sentence to the recipient's published work. Do not mass-message people, imply a prior relationship, or claim that the recipient has been selected based on private information.

## 45–60 second recording plan

Record the actual terminal and test output from a clean checkout. Do not fabricate a competing product's behavior or show a simulated “ordinary agent” silently accepting poison.

- **0–5s:** Show the repository and the exact commit SHA.
- **5–18s:** Run `test_untrusted_input_is_not_promoted`; show the passing result.
- **18–31s:** Run `test_manifest_does_not_allow_client_supplied_trust_or_lineage_fields`; show the passing result.
- **31–47s:** Run `test_refutation_and_conflict_are_preserved`; show the assertion for `CONFLICT`.
- **47–60s:** Show the three-test summary and the challenge URL. Include a small caption: “Local automated tests; not a production or multi-tenant security certification.”

Suggested final frame:
“Don't trust the claim. Reproduce the test.”

## 30-day validation targets

These are goals, not achieved results.

- **Days 1–7:** Publish the challenge after the PR is reviewed; invite technical review in relevant public communities, following each community's rules.
- **Days 8–14:** Collect reproducible issues and classify them as confirmed defect, test gap, documentation gap, or unsupported assumption.
- **Days 15–21:** Fix only independently reproduced issues on isolated branches; add regression tests; publish exact before/after results.
- **Days 22–30:** Seek 5–10 engineers who actually run the challenge and 1–3 pilot integrations. Count only verified runs and real integrations, not likes or impressions.

Track: unique challenge runs (where observable), completed reviews, reproducible findings, fixed regressions, pilot integrations, and unresolved security blockers.

## Launch gates

Do not advertise a public multi-user trial until all of the following exist and pass:

1. Per-user authentication and server-side identity binding; clients cannot choose another tenant's identity.
2. Separate memory, KAE ledger, trust store, and audit namespace per tenant.
3. Tests proving user A cannot read, overwrite, infer, or enumerate user B's memory, trust keys, evidence, or ledger.
4. Tests for concurrent requests, restart/recovery, path traversal, authorization failures, and tenant deletion/export boundaries.
5. Independent review of the deployed configuration and a clean test report tied to the exact deployed commit.

Until those gates pass, use local isolated test fixtures only. Never distribute a shared bearer token as a substitute for tenant isolation.
