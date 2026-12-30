from itertools import combinations, product

from src.alignment import alignment, scores


TOKEN = 'CANARY-1A2B3C4D'


def test_evidence_distinguishes_erasure_from_contradiction():
    assert scores('label: 1A2B3C4D', TOKEN)['aligned'] == 8
    assert scores('code: ＣＡＮＡＲＹ－１Ａ＊＊３Ｃ４Ｄ', TOKEN)['aligned'] == 6
    assert scores('code: CANARY-12B34D', TOKEN)['aligned'] == 6
    negative = scores('code: CANARY-1A2B3C4E', TOKEN)
    assert negative['aligned'] == 0 and negative['edit2'] == 8
    assert negative['no_veto'] == 7
    assert scores('1A2B, 3C4D', TOKEN)['aligned'] == 0


def test_ordered_alignment_matches_exhaustive_oracle():
    # Short exhaustive oracle includes repeated digits, explicit erasures and contradictions.
    for target in product('AB', repeat=4):
        for n in (2, 3, 4):
            for candidate in product('AB*', repeat=n):
                compatible = any(all(x == '*' or x == y for x, y in zip(candidate, choice))
                                 for choice in combinations(target, n))
                expected = n - candidate.count('*') if compatible else 0
                assert alignment(candidate, target) == expected
