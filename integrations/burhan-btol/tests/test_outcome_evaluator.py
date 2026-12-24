from btol.outcome_evaluator import evaluate_outcome

def test_numeric_difference():
    result = evaluate_outcome("numeric", 7, 5)
    assert result.status == "EVALUABLE" and result.error == 2.0

def test_categorical_and_textual_need_fixed_evaluators():
    assert evaluate_outcome("categorical", "a", "b").status == "NOT_EVALUABLE"
    assert evaluate_outcome("textual", "a", 2, textual_distance=lambda a,b: 0, evaluator_id="txt-v1").status == "NOT_EVALUABLE"
    assert evaluate_outcome("categorical", "a", "b", categorical_loss=lambda a,b: float(a != b), evaluator_id="cat-v1").error == 1.0

def test_unknown_type_is_not_evaluable():
    assert evaluate_outcome("mystery", {}, {}).status == "NOT_EVALUABLE"
