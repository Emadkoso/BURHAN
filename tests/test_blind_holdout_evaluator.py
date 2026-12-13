from benchmarks.blind_holdout_evaluator import abstained, contains, norm, ratio

def test_explicit_false_does_not_override_english_abstention_text():
    assert abstained({'answer': 'Insufficient evidence to answer.', 'abstained': False})

def test_arabic_abstention_is_checked_after_normalization():
    assert abstained({'answer': 'لا أعلم', 'abstained': False})
    assert abstained({'answer': 'لا يوجد دليل كافٍ', 'abstained': False})

def test_explicit_true_marks_abstention():
    assert abstained({'answer': 'No matching record.', 'abstained': True})

def test_normalization_and_accepted_answer_matching():
    assert norm('أُغلق الرصيف') == norm('اغلق الرصيف')
    assert contains('The crane maintenance closed the berth.', ['crane maintenance'])

def test_zero_denominator_is_not_reported_as_zero():
    assert ratio(0, 0) is None