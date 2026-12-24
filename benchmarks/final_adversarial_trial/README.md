# BURHAN Final Adversarial Acceptance Trial

**Status:** frozen acceptance protocol; execution is pending in the user's checkout.

This is one integrated pytest test, not another SQLite-vs-KAE benchmark. It tests
BURHAN's own evidence-accountability kernel, shared cognitive-cycle memory
journal, and Covenant audit chain in one deterministic scenario.

## Frozen command

Run from the repository root:

```bash
python -m pytest -q tests/test_burhan_final_adversarial_trial.py
```

No network access, model provider, paid API, secrets, or external service is
required. The HMAC key is a test-only constant and must never be used outside
this test.

## Frozen acceptance criteria

The trial passes only if every assertion in the single test passes:

1. **Evidence eligibility:** authenticated-but-unverified content remains UNKNOWN.
2. **Assumption lineage:** invalidating an assumption root invalidates a derived
   consequence transitively, without erasing its historical ledger event.
3. **Independent provenance:** two disjoint source roots count as independent;
   a copied/derived path sharing one root does not create independence.
4. **Scope discipline:** evidence in a narrower recorded scope cannot answer a
   broader requested scope.
5. **Logical structure:** premises within one justification behave as AND;
   alternative justifications behave as OR.
6. **Four-valued epistemics:** support and refutation coexist as CONFLICT, and
   CONFLICT is not admissible.
7. **Deterministic restoration:** KAE serialization, hash-chain verification,
   and replay preserve the evaluated outcomes.
8. **Cognitive-cycle safety:** an unverified observation remains UNKNOWN and
   its decision is blocked; execution authorization remains false.
9. **Memory continuity:** only supported claims are projected into TII memory,
   and the value remains retrievable after recreating the coordinator over the
   same persisted working-memory state.
10. **Audit binding and durability:** each KAE event is represented by a
    Covenant envelope; the SQLite chain and external HMAC checkpoint verify
    after close/reopen.
11. **Adversarial integrity:** after a database-owner-style rewrite and full
    local re-hash of the suffix, local chain verification may succeed, but the
    independently held HMAC checkpoint must reject the rewritten anchored
    history.

There is no percentage threshold and no post-run adjustment: **all assertions
pass = PASS; any assertion fails = FAIL.** The result must be reported exactly
as produced by pytest.

## Interpretation boundary

This trial is deliberately limited to the implemented core mechanisms above.
It does **not** claim to test natural-language understanding across languages,
live LLM-provider switching, external source identity verification, or every
BURHAN subsystem. The coordinator recreation tests persistence independence
from a particular model instance; it is not a live provider-switch experiment.
The booleans for source authentication and content verification remain
host-supplied assessments, not cryptographic verification performed by KAE.

No SQLite epistemic imitation is used as a KAE competitor. SQLite appears only
in its actual role as Covenant audit persistence.

## Change-control boundary

- Based on v2 branch commit `7d6ba2236ca9206f43c371da2228e53eb32b20ec`.
- Isolated branch: `research/final-adversarial-acceptance-20261224`.
- No changes to `main`, no pull request, no merge, no release, no deployment.
- No production kernel changes; only this test and its protocol documentation.
- v1 and v2 artifacts remain untouched.
