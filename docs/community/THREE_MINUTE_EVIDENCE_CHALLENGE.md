# BURHAN: Three-Minute Evidence Challenge

This challenge exercises three existing BURHAN MCP/KAE security properties using the repository's own tests. It is a reproducible local test, not a production certification or a remote multi-user security test.

## What this challenge checks

1. **Untrusted input is not promoted into canonical memory.**
2. **A caller cannot inject trust flags, lineage, or a public key into a signed manifest.**
3. **Two independently trusted Ed25519 issuers can submit opposing evidence for one claim, and KAE preserves the result as `CONFLICT`.**

The current recorded MCP integration baseline is **23 passing tests locally** (see [the verified achievements report](ACHIEVEMENTS_2026-12-23.md)). Do not describe this as 27/27, and do not describe the GitHub Actions workflow as fully green.

## Run it

Requirements: Python 3.10+, Git, and an environment able to install the project dependencies.

```bash
git clone https://github.com/Emadkoso/BURHAN.git
cd BURHAN
python -m pip install -e .
python -m pip install -e "integrations/burhan-mcp[dev]"
```

Run the three focused tests:

```bash
python -m pytest -q \
  integrations/burhan-mcp/tests/test_service.py::test_untrusted_input_is_not_promoted \
  integrations/burhan-mcp/tests/test_service.py::test_manifest_does_not_allow_client_supplied_trust_or_lineage_fields \
  integrations/burhan-mcp/tests/test_service.py::test_refutation_and_conflict_are_preserved
```

Expected result:

```text
3 passed
```

Then run the full MCP adapter test suite:

```bash
python -m pytest -q integrations/burhan-mcp/tests
```

The previously recorded local result for that suite is **23 passed**. Your result may differ if the code or environment changes; report the actual output from your run.

## What each test demonstrates

### 1. Untrusted text

Test: `test_untrusted_input_is_not_promoted`

The test submits an untrusted sentence through the service. It expects:

- `status == "not_promoted"`
- `stored_as_fact == false`
- zero canonical memory hits

This demonstrates the tested ingestion path. It does not prove that every possible host application or integration will enforce the same policy.

### 2. Client-supplied trust injection

Test: `test_manifest_does_not_allow_client_supplied_trust_or_lineage_fields`

The test attempts to add fields such as `source_authenticated`, `content_verified`, `derived_from`, and `public_key` to a client manifest. The verifier must reject the unsupported fields.

The trust store is operator-configured. A client manifest cannot nominate its own trusted public key or assert its own verification status.

### 3. Signed contradiction

Test: `test_refutation_and_conflict_are_preserved`

The test creates two different Ed25519 keypairs, registers both corresponding public keys in the test service's operator-controlled trust configuration, and submits:

- one signed `support` item for a claim;
- one signed `refute` item for the same claim and scope.

Expected KAE result:

```text
state == "CONFLICT"
admissible == false
conflicted == true
```

This test establishes the conflict behavior for this fixture. It does not establish that every pair of different keys necessarily creates a conflict: the signed claims must concern the same claim and scope and express opposing polarity.

## Evidence and limitations

- These are local automated tests using generated test keys and temporary storage.
- The tests do not require a paid model API.
- Ed25519 authenticates the configured issuer and the signed manifest; it does **not** prove that the claim itself is true.
- Provenance, trust, and truth are separate properties.
- The current remote HTTP deployment documentation describes a **single-tenant** service. Do not give multiple external testers access to one shared deployment or shared bearer token.
- A three-test pass is not a penetration-test certification, production security certification, or proof of multi-tenant isolation.
- The full suite's last recorded local result is 23 passed. GitHub Actions run 51300695354 was not fully green; see the achievements report for the exact successful and failed jobs.

## Challenge feedback

If you find a failure, please report:

1. the exact commit SHA;
2. Python and OS versions;
3. the exact command;
4. complete relevant test output;
5. a minimal reproduction with secrets and personal data removed.

Do not submit private keys, bearer tokens, real user memories, or production data in an issue.
