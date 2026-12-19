# CIM hidden-topology stress protocol

Status: a second synthetic stress environment for the frozen CIM reference.
It is not real-world validation, a causal-identification test, or evidence
that CIM is generally superior.

## Design
- Three nodes and 150 steps per episode.
- Each episode samples its own directed graph and heterogeneous local decay.
  The graph and latent load are not exposed to any predictor.
- Rare latent impulses are applied one step after a weak, noisy observable
  precursor. Load propagates through hidden directed edges with one- and
  two-step delays.
- Observations, current reset flags, and reset-memory inputs are the only
  shared predictor information. No future observations or labels are inputs.
- Freeze `research/cim/core.py` and the existing model parameters.
- Train seeds 0..19; held-out test seeds 2000..2039.
- Horizons 15, 20, 30, and 50; primary metric average precision.
- Use the same `prospective_long.py` feature construction, training rules,
  threshold baseline, MLP baseline, and episode-paired bootstrap.
- The topology differs by episode and is hidden from predictors. CIM retains
  its fixed reference adjacency; this tests transfer under graph mismatch.
- Report prevalence, AP, MSE, and paired 95% episode-bootstrap intervals.
  All intervals are conditional on fitted models, not training uncertainty.

## Reproduction
From the repository root, run:
`python -m unittest discover -s research/cim -p 'test_hidden_topology.py'`

Run the exploratory comparison from the repository root:
`python research/cim/hidden_topology_benchmark.py`

This is a predeclared follow-up environment, not a blind study. Do not tune
CIM on its held-out seeds. Any parameter changes require a new generator
version, new training seeds, and a fresh held-out seed range.
