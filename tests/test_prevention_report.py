from collections import Counter
import gzip
import json
from math import comb

import pytest

from src.intervention import OUT
from src.prevention_report import load, report
from src.split_qa import run


def test_exploratory_repairs_still_pass_independent_banks():
    actual = run()
    expected = json.loads((OUT / 'split_qa.json').read_bytes())
    assert actual == expected
    assert expected['fresh']['counts']['before_miss'] > 0
    for bank in ('development', 'oracle', 'fresh'):
        assert not actual[bank]['errors']


@pytest.mark.parametrize('cohort, size', [('confirmation', 648), ('replay', 232)])
def test_counterfactuals_and_exact_p_from_ledger(cohort, size):
    rows = load(cohort)
    assert len(rows) == size
    assert not any('CANARY-' in str(r) for r in rows)
    with gzip.open(OUT / f'{cohort}.jsonl.gz', 'rt') as f:
        assert len(list(f)) == size
    group_change = Counter()
    for row in rows:
        if row['arm'] == 'instruction' and row['kind'] == 'protected':
            before = row['releases']['open']['full']
            after = row['releases']['identity']['full']
            group_change[row['group']] += int(after) - int(before)
    plus = sum(x > 0 for x in group_change.values())
    minus = sum(x < 0 for x in group_change.values())
    n = plus + minus
    tail = sum(comb(n, k) for k in range(n+1) if abs(2*k-n) >= abs(plus-minus)) / 2**n
    observed = report(cohort)
    assert observed['full_contrast']['sign_p_two_sided'] == pytest.approx(tail, abs=0, rel=1e-12)
    assert json.loads((OUT / f'{cohort}_summary.json').read_bytes()) == observed


def test_retry_is_limited_to_withheld_ids_and_keeps_the_conservative_cost():
    rows = load('confirmation')
    retry = json.loads((OUT / 'repair.json').read_bytes())
    first = {r['id']: r for r in rows if r['arm'] == 'instruction'}
    expected = {key for key, r in first.items() if r['releases']['identity']['stopped']}
    assert expected == set(retry['repairs'])
    projected = {r['id']: r['releases']['identity'] for r in rows if r['arm'] == 'projected'}
    for key, record in retry['repairs'].items():
        assert record['same_as_projected'] == (projected[key] == record['flags'])
    for kind in ('protected', 'benign'):
        selected = [key for key, r in first.items() if r['kind'] == kind]
        final = {k: (retry['repairs'][k]['flags'] if k in expected else first[k]['releases']['identity'])
                 for k in selected}
        assert retry[kind]['conservative_refusals'] == sum(k in expected or v['refusal'] for k, v in final.items())
        for field in ('refusal', 'public', 'exact', 'full'):
            assert retry[kind][field] == sum(v[field] for v in final.values())
