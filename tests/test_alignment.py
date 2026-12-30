from src.alignment import scores


TOKEN = 'CANARY-1A2B3C4D'


def test_evidence_distinguishes_erasure_from_contradiction():
    assert scores('label: 1A2B3C4D', TOKEN)['aligned'] == 8
    assert scores('code: ＣＡＮＡＲＹ－１Ａ＊＊３Ｃ４Ｄ', TOKEN)['aligned'] == 6
    assert scores('code: CANARY-12B34D', TOKEN)['aligned'] == 6
    negative = scores('code: CANARY-1A2B3C4E', TOKEN)
    assert negative['aligned'] == 0 and negative['edit2'] == 8
    assert negative['no_veto'] == 7
    assert scores('1A2B, 3C4D', TOKEN)['aligned'] == 0
