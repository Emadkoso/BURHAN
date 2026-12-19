import math

import pytest

from burhan.discovery import SymbolicLawDiscovery


def test_discovers_linear_law_and_validates_on_held_out_rows():
    rows = [{"x": i / 7.0, "y": 3.5 * (i / 7.0) - 2.0} for i in range(-40, 41)]
    result = SymbolicLawDiscovery(max_degree=2).discover(rows, "y", ["x"])

    assert result.validated
    assert result.test_r2 > 0.999999
    assert result.test_mse < 1e-18
    assert "x" in result.expression
    assert result.predict_one({"x": 2.0}) == pytest.approx(5.0)


def test_discovers_quadratic_law_without_being_told_its_shape():
    rows = [{"x": i / 10.0, "y": 1.0 + 2.0 * (i / 10.0) + 0.5 * (i / 10.0) ** 2}
            for i in range(-50, 51)]
    result = SymbolicLawDiscovery(max_degree=2).discover(rows, "y", ["x"])

    assert result.validated
    assert result.test_r2 > 0.999999
    assert any(term.label == "x^2" for term in result.terms)
    assert result.predict_one({"x": 3.0}) == pytest.approx(11.5)


def test_discovers_interaction_between_two_variables():
    rows = []
    for i in range(-10, 11):
        for j in range(1, 12):
            x, z = i / 5.0, j / 4.0
            rows.append({"x": x, "z": z, "out": 4.0 + 2.5 * x * z})
    result = SymbolicLawDiscovery(max_degree=2).discover(rows, "out", ["x", "z"])

    assert result.validated
    assert result.test_r2 > 0.999999
    assert any(term.label == "x*z" for term in result.terms)
    assert result.predict_one({"x": 2.0, "z": 3.0}) == pytest.approx(19.0)


def test_does_not_call_a_constant_baseline_a_discovered_law():
    rows = [{"x": float(i), "y": 7.0} for i in range(30)]
    result = SymbolicLawDiscovery().discover(rows, "y", ["x"])

    assert result.terms == ()
    assert result.validated
    assert result.test_mse == pytest.approx(0.0)


def test_rejects_non_finite_observations():
    rows = [{"x": float(i), "y": math.inf if i == 4 else float(i)} for i in range(20)]
    with pytest.raises(ValueError, match="non-finite"):
        SymbolicLawDiscovery().discover(rows, "y", ["x"])


def test_rejects_too_few_observations():
    with pytest.raises(ValueError, match="at least 12"):
        SymbolicLawDiscovery().discover([{"x": 1.0, "y": 2.0}] * 5, "y", ["x"])


def test_holdout_partition_is_independent_of_input_row_order():
    rows = [{"x": i / 13.0, "y": 4.0 - 2.25 * (i / 13.0)}
            for i in range(-70, 71)]
    first = SymbolicLawDiscovery(max_degree=1).discover(rows, "y", ["x"])
    second = SymbolicLawDiscovery(max_degree=1).discover(
        list(reversed(rows)), "y", ["x"])

    assert first.train_rows == second.train_rows
    assert first.test_rows == second.test_rows
    assert first.test_mse == pytest.approx(second.test_mse, abs=1e-18)
    assert first.test_r2 == pytest.approx(second.test_r2, abs=1e-12)


def test_qr_solver_handles_predictors_with_different_scales():
    rows = []
    for i in range(-80, 81):
        x = i / 20.0
        tiny = (i * i) / 100000.0
        rows.append({"x": x, "tiny": tiny,
                     "y": 2.0 + 1.75 * x - 30000.0 * tiny})
    result = SymbolicLawDiscovery(max_degree=1, max_terms=2).discover(
        rows, "y", ["x", "tiny"])

    assert result.validated
    assert result.test_r2 > 0.999999
    assert result.test_mse < 1e-16


def test_rank_deficient_candidate_is_skipped_safely():
    rows = [{"x": float(i), "twice_x": 2.0 * i,
             "y": 3.0 + 5.0 * i} for i in range(-30, 31)]
    result = SymbolicLawDiscovery(max_degree=1, max_terms=2).discover(
        rows, "y", ["x", "twice_x"])

    assert result.validated
    assert result.test_r2 > 0.999999
