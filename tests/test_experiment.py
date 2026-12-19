import pytest

from burhan.discovery import DiscoveredLaw, LawTerm
from burhan.experiment import select_discriminating_experiment


def model(scale, offset=0.0):
    return DiscoveredLaw(
        target="y", variables=("x",), terms=(LawTerm((("x", 1),)),),
        coefficients=(offset, scale), train_mse=0.0, test_mse=0.0,
        baseline_test_mse=1.0, test_r2=1.0, train_rows=10, test_rows=3,
        validated=True, expression=f"y = {offset} + {scale}*x",
    )


def test_selects_candidate_where_models_disagree_most():
    result = select_discriminating_experiment(
        [model(1.0), model(2.0)],
        [{"x": 1.0}, {"x": 5.0}, {"x": 2.0}],
    )
    assert result.candidate == {"x": 5.0}
    assert result.predictions == pytest.approx((5.0, 10.0))
    assert result.disagreement_variance == pytest.approx(6.25)
    assert result.model_count == 2


def test_ties_are_reproducible_and_keep_input_order():
    result = select_discriminating_experiment(
        [model(1.0), model(-1.0)],
        [{"x": -2.0}, {"x": 2.0}],
    )
    assert result.candidate == {"x": -2.0}


def test_requires_competing_models_and_candidates():
    with pytest.raises(ValueError, match="at least two"):
        select_discriminating_experiment([model(1.0)], [{"x": 1.0}])
    with pytest.raises(ValueError, match="at least one"):
        select_discriminating_experiment([model(1.0), model(2.0)], [])


def test_rejects_incompatible_models_and_invalid_candidates():
    other_target = DiscoveredLaw(
        target="z", variables=("x",), terms=(), coefficients=(0.0,),
        train_mse=0.0, test_mse=0.0, baseline_test_mse=1.0, test_r2=1.0,
        train_rows=10, test_rows=3, validated=True, expression="z = 0",
    )
    with pytest.raises(ValueError, match="same target"):
        select_discriminating_experiment([model(1.0), other_target], [{"x": 1.0}])
    with pytest.raises(ValueError, match="non-finite"):
        select_discriminating_experiment(
            [model(1.0), model(2.0)], [{"x": float("inf")}]
        )
