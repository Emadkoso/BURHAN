# BURHAN Research V8 — experimental prototype

This isolated module uses the existing discovery QR fitter and a bounded feature
grammar (identity, square, absolute value, positive hinge, pair products).
Training residuals rank candidates; validation selects models. This is not
unrestricted concept invention or a causal inference engine. Validation is
reused for selection and screening, so it is not an independent final test.
The gate returns CANDIDATE or ABSTAIN, not verified truth.

Run from repository root (Python 3.11, standard library only):

```sh
python -m unittest discover -s tests -p test_research_v8.py
python -m benchmarks.research_v8_smoke --seeds 100 --out v8_results.csv
```

The smoke benchmark is a synthetic quadratic example, not a blind comparative
study. Its test split must not be used to tune the model. No V5/V6/V7 comparison,
causal intervention, persistent cross-task memory, or independent strategy
promotion is implemented yet. Do not interpret candidate acceptance as proof.
The Quran-inspired motivation is verification and epistemic humility; it is not
scientific evidence for the algorithm. No production kernel is modified.
