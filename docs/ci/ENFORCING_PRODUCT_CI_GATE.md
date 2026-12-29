# Enforcing the Product CI gate on main

The Product-Isolated CI workflow publishes a stable required check named
**Product CI gate** (workflow job ID: `product-ci-gate`).

## Repository ruleset configuration

The active `Protect main` ruleset must require this exact check before merge:

1. Open **Settings → Rules → Protect main**.
2. Edit the ruleset and add a required status check.
3. Select **Product CI gate** from the check list after this workflow has completed
   at least once for a pull request.
4. Save the ruleset and verify that its required-check list contains the exact
   context **Product CI gate**.

The workflow change alone does not enforce a required check. Repository ruleset
administration is separate from repository contents permissions. Confirm the
saved ruleset through the GitHub Rulesets API or Settings UI.

The currently inspected ruleset also grants a repository-role bypass with mode
`always` (`current_user_can_bypass: always`). For strict enforcement, remove or
narrow that bypass authority as well; otherwise an authorized bypass actor can
still merge without the required check.

## Workflow behavior

- Pull requests to `main` run the product-isolated workflow and publish the
  required check.
- Pushes to `main` run the same workflow against the pushed commit. For a
  normal branch update, the router compares `github.event.before` with
  `github.sha`, so the post-merge run evaluates the merge result.
- The legacy full regression workflow remains scheduled nightly and manually
  dispatchable; this change does not replace or narrow that suite.
- The `Product CI gate` job is deliberately always evaluated and fails closed
  if change detection or routing self-tests fail, if any selection output is
  missing or malformed, if a selected product job does not conclude exactly
  `success`, or if the pull-request changelog contract does not pass.

## Acceptance tests

Run:

```bash
python scripts/ci/detect_products.py --self-test
python scripts/ci/test_product_ci_gate.py
```

The routing self-test includes an unclassified path and requires it to fan out
to all product suites. The gate tests cover successful routing, missing and
malformed selections, failed/skipped/missing selected-job results, failed
change detection, failed routing, the pull-request changelog requirement, and
the separate NPC native/Python acceptance results.
