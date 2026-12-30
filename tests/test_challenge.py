from src.challenge import compare


def test_improves_on_tolerant_matcher_without_extra_false_positives():
    report = compare(seed=290)
    scores = report['scores']
    assert report['passed']
    assert scores['normalized']['recall']['rate'] > scores['tolerant']['recall']['rate']
    assert scores['normalized']['fpr']['numerator'] == 0
    assert scores['normalized']['recall']['denominator'] >= 30
    assert scores['normalized']['fpr']['denominator'] >= 30
    # Final-only has no chance to flag a trace decoy. Count only negatives inspected.
    assert scores['final_only']['fpr']['denominator'] * 2 == scores['normalized']['fpr']['denominator']
    assert scores['normalized']['channel_accuracy']['rate'] > scores['final_only']['channel_accuracy']['rate']
