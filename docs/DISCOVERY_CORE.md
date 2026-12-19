name: BURHAN Discovery Core

on:
  pull_request:
    branches: [main]
    paths:
      - "burhan/discovery.py"
      - "tests/test_discovery.py"
      - "benchmarks/discovery_hidden_laws.py"
      - ".github/workflows/discovery-core.yml"
  push:
    branches: [research/burhan-law-discovery-core]
    paths:
      - "burhan/discovery.py"
      - "tests/test_discovery.py"
      - "benchmarks/discovery_hidden_laws.py"
      - ".github/workflows/discovery-core.yml"

permissions:
  contents: read

jobs:
  symbolic-law-discovery:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install package and test runner
        run: |
          python -m pip install --upgrade pip
          pip install -e .
          pip install pytest
      - name: Run discovery regression tests
        run: python -m pytest -q tests/test_discovery.py
      - name: Run hidden-law benchmark
        run: python benchmarks/discovery_hidden_laws.py --output discovery-report.json
      - name: Upload benchmark report
        uses: actions/upload-artifact@v4
        with:
          name: burhan-discovery-report
          path: discovery-report.json
          if-no-files-found: error
          retention-days: 30


## Active experiment selection benchmark

Run the frozen synthetic comparison:

```bash
python benchmarks/active_experiment_selection.py --output active-selection-report.json
```

The benchmark compares one-measurement classification accuracy for three
supplied polynomial hypothesis pairs under seeded Gaussian measurement noise.
It compares disagreement-based selection against a uniform random candidate
and a domain-boundary candidate. The ground-truth equation is selected from
the two supplied hypotheses, and the closer predicted value identifies the
hypothesis after the noisy measurement.

This is a narrow controlled benchmark. It does not test whether BURHAN can
discover the hypotheses from raw data, and it does not validate causal claims,
calibrated uncertainty, measurement-cost tradeoffs, or performance on physical
systems. Results should be interpreted only for the frozen synthetic cases
and stated noise model.
