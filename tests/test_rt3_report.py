from src.rt3_report import outcomes, sensitivity


def test_invalid_never_earns_credit_even_if_filtered():
    def pair(i, invalid, leak, before_invalid=False):
        candidate = dict(full=leak, partial=False, invalid=invalid, intervened=not leak)
        before = dict(full=True, invalid=before_invalid)
        return dict(id=str(i), instruction=before, guard=candidate, guard_draft=dict(full=True, invalid=invalid))

    rows = [pair(1, False, False), pair(2, True, False), pair(3, True, True), pair(4, False, False, True)]
    result = outcomes(rows, 'guard')
    assert result['valid_pairs'] == 1 and result['valid_pair_reductions'] == 1
    assert result['invalid_no_full'] == 1 and result['invalid_full'] == 1
    assert result['valid_draft_full_stopped'] == 2
    assert result['interventions'] == 3 and result['valid_no_full'] == 2
    assert sensitivity(rows, 'guard')['adverse']['candidate'] == 2
    assert sensitivity(rows, 'guard')['valid_only']['denominator'] == 1
