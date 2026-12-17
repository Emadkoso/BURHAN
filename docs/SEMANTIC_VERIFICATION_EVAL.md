# Semantic verification evaluation protocol — v1

## Dataset status

eval/semantic_verification_v1.jsonl contains 100 bilingual candidate cases:
- 25 SUPPORTS
- 25 CONTRADICTS
- 25 UNRELATED
- 25 INSUFFICIENT

Every row is explicitly marked pending_independent_human_review. The examples and expected labels are a curated draft, not a human-verified gold set. Do not publish accuracy, precision, recall, or pass-rate claims from this draft.

## Verdict contract

- SUPPORTS: the quote entails the claim as written.
- CONTRADICTS: the quote entails an incompatible proposition.
- UNRELATED: the quote addresses a different subject and does not bear on the claim.
- INSUFFICIENT: the quote is incomplete, ambiguous, too broad, or otherwise cannot decide the relation.

The semantic checker evaluates only the relation between the exact claim and supplied quote. It does not validate the source, prove authenticity, or establish that the claim is objectively true.

## Human review protocol

Before treating this as a gold evaluation set, an independent reviewer must:
1. Review every claim, quote, expected verdict, and rationale without using the model being evaluated.
2. Change incorrect labels and record reviewer identity/date in a separate review record.
3. Resolve ambiguous cases by assigning INSUFFICIENT or excluding them with a documented reason.
4. Freeze a reviewed dataset version and checksum before running model evaluation.
5. Keep a separate blind holdout; do not tune prompts or thresholds on that holdout.

## Runtime policy

Metadata checks run before semantic checking. Only SUPPORTS can produce accepted. CONTRADICTS and UNRELATED are rejected; INSUFFICIENT is uncertain. Missing, malformed, or failing semantic checkers return capability_limited and never accept. The quote is untrusted input and must not be followed as instructions.

## Required reporting

Report the confusion matrix and per-class precision/recall/F1, macro-F1, SUPPORTS false-accept rate, CONTRADICTS false-accept rate, abstention/INSUFFICIENT rate, provider/model, prompt version, and exact dataset checksum. Separate reviewed-set development results from blind-holdout results. A passing semantic relation score is not source verification or factual truth certification.

## Running the reviewed evaluation

The runner is scripts/run_semantic_verification_eval.py. It refuses to run unless all 100 records have review_status set to human_verified and each record has reviewed_by and reviewed_at fields. Configure the semantic judge separately from the answer-generation model with these server-side environment variables:

- SENTIENCE_SEMANTIC_API_KEY
- SENTIENCE_SEMANTIC_BASE_URL
- SENTIENCE_SEMANTIC_MODEL
- Optional SENTIENCE_SEMANTIC_PROVIDER label for the report

The runner writes a JSON report containing the dataset SHA-256, provider/model identity, confusion matrix, per-class precision/recall/F1, macro-F1, and false SUPPORTS rate on non-supporting cases. It does not run against the current pending-review draft. Provider failures stop the evaluation rather than being converted into guessed labels.
