from pathlib import Path

import numpy as np
import pytest

from benchmarks.cim_tep_external_validation import (
    N_FEATURES,
    average_precision,
    estimate_normalizer_and_graph,
    load_series,
    roc_auc,
)


def test_load_series_requires_52_finite_columns(tmp_path: Path):
    valid = tmp_path / "valid.dat"
    np.savetxt(valid, np.ones((8, N_FEATURES)))
    assert load_series(valid).shape == (8, N_FEATURES)

    transposed = tmp_path / "transposed.dat"
    np.savetxt(transposed, np.ones((N_FEATURES, 500)))
    assert load_series(transposed).shape == (500, N_FEATURES)

    invalid = tmp_path / "invalid.dat"
    np.savetxt(invalid, np.ones((8, N_FEATURES - 1)))
    with pytest.raises(ValueError):
        load_series(invalid)


def test_normalizer_and_lagged_graph_use_only_supplied_normal_training_data():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(400, N_FEATURES))
    x[:, 1:] += 0.6 * x[:, :-1]
    mean, scale, weights = estimate_normalizer_and_graph(x)
    assert mean.shape == (N_FEATURES,)
    assert scale.shape == (N_FEATURES,)
    assert weights.shape == (N_FEATURES, N_FEATURES)
    assert np.isfinite(weights).all()
    assert np.all(weights >= 0)
    assert np.all(np.diag(weights) == 0)
    assert np.count_nonzero(weights, axis=1).max() <= 3


def test_average_precision_and_roc_auc_are_well_defined():
    labels = np.array([0, 0, 1, 1], dtype=np.int8)
    scores = np.array([0.1, 0.2, 0.8, 0.9])
    assert average_precision(labels, scores) == pytest.approx(1.0)
    assert roc_auc(labels, scores) == pytest.approx(1.0)


def test_graph_builder_rejects_short_training_series():
    with pytest.raises(ValueError):
        estimate_normalizer_and_graph(np.ones((N_FEATURES, N_FEATURES)))
