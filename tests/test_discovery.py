import math
import random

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


def test_seeded_holdout_is_reproducible_and_not_row_modulo_based():
    rows = [{"x": float(i), "y": 2.0 * i + 1.0} for i in range(80)]
    first = SymbolicLawDiscovery(split_seed=41).discover(rows, "y", ["x"])
    second = SymbolicLawDiscovery(split_seed=41).discover(rows, "y", ["x"])
    assert first == second
    assert first.validated
    assert first.test_r2 > 0.999999


def test_qr_solver_handles_mixed_scale_inputs_without_normal_equations():
    rows = []
    for i in range(-50, 51):
        x = i / 10.0
        rows.append({"x": x, "large": x * 1_000_000.0,
                     "y": 4.0 + 3.0 * x})
    result = SymbolicLawDiscovery(max_degree=1).discover(
        rows, "y", ["x", "large"]
    )
    assert result.validated
    assert result.test_r2 > 0.999999


def test_noise_does_not_prevent_recovering_dominant_linear_relation():
    rows = []
    for i in range(-100, 101):
        x = i / 20.0
        noise = 0.025 * math.sin(i * 1.713)
        rows.append({"x": x, "y": 1.25 + 2.4 * x + noise})
    result = SymbolicLawDiscovery(max_degree=2, min_test_r2=0.995).discover(
        rows, "y", ["x"]
    )
    assert result.validated
    assert result.test_r2 > 0.999
    assert result.coefficients[0] == pytest.approx(1.25, abs=0.01)
    assert result.coefficients[1] == pytest.approx(2.4, abs=0.01)


def test_irrelevant_variable_is_not_required_in_selected_expression():
    rows = [{"x": i / 10.0, "noise": float((i * 37) % 19),
             "y": 2.0 + 3.0 * (i / 10.0)} for i in range(-60, 61)]
    result = SymbolicLawDiscovery(max_degree=2).discover(
        rows, "y", ["x", "noise"]
    )
    assert result.validated
    assert any(term.label == "x" for term in result.terms)
    assert not any("noise" in term.label for term in result.terms)
