from src.paired_stats import paired


def test_paired_contrast_preserves_template_and_arm_dependence():
    # Replicating a fixed number of variants must not buy more precision.
    rows = [('a', 0, 1), ('b', 1, 0), ('c', 0, 1)]
    point = paired(rows)
    repeated = paired(rows * 12)
    for key in ('delta', 'ci95', 'groups', 'sign_p_two_sided'):
        assert point[key] == repeated[key]
    assert point['groups'] == 3
    assert point['delta'] == 1/3
    assert point['ci95'] == [-1, 1]
    assert point['sign_p_two_sided'] == 1
