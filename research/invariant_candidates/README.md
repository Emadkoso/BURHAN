# BURHAN invariant candidates — isolated research suite

This directory contains offline reference contracts for four candidates that
complement the existing `research/purpose_bound_disclosure/` experiment.
Nothing here is imported by the BURHAN runtime or changes production behavior.

## Included candidates

1. **Purpose-Bound Disclosure** (existing sibling experiment): require an
   exact purpose, recipient, authorized-field allowlist, expiry, and revocation
   check. The suite exercises three disclosure boundaries: model provider,
   external tool, and client response.
2. **Testimony Coverage Bound**: a claim of completeness is rejected when any
   required topic is uncovered. An incomplete result remains explicitly
   incomplete; coverage does not prove truth or credibility.
3. **Responsibility Attribution Guard**: attribution is not established unless
   knowledge, authority, capability, and intent each have verified evidence
   references.
4. **Adjudication Symmetry**: a party-swapped equivalent result must equal the
   original result with party labels swapped. This is a consistency check, not
   an adjudication engine.
5. **Proportional Consequence Bound**: a proposed consequence may not exceed
   an externally supplied policy cap. This contract does not calculate the
   cap or decide what policy should be.

The explicitly excluded **Counter-Evidence Coverage Invariant** is not added.

## Run offline

From the repository root:

    python -m unittest discover -s research/invariant_candidates -p 'test_*.py' -v

Run the original disclosure contract separately:

    cd research/purpose_bound_disclosure && python -m unittest -v

The suite uses only the Python standard library. No network, database, paid
API, credentials, or third-party packages are needed.

## Scope and limitations

These are reference contracts and tests only. They do not authenticate
identities or evidence, establish legal standards, prove source truth, or
integrate with KAE, TII, Al-Mizan, the agent runtime, or any application.
They must not be represented as production enforcement. Any later runtime
integration requires a separate threat model, boundary mapping, and explicit
review.
