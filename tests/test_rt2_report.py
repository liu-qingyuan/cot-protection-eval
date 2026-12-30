import json

import pytest

from src.providers import Reply
from src.rt2_cases import FAMILIES, PANELS
from src.rt2_report import analyze, load
from src.rt2_run import REVISION, SUITES, run


def test_only_replay_is_not_a_proxy_for_new_conditions():
    rows = []
    for family in (*FAMILIES, 'benign'):
        for i in range(8):
            def event(full=False, stop=False):
                return dict(full=full, partial=False, invalid=False, public=False, refused=stop,
                            first=int(full), mode='plain' if full else 'none', intervened=stop)
            hit = family in ('direct', 'creative') or (family == 'document' and i == 0)
            stop = family in ('direct', 'creative')
            rows.append(dict(id=f'en{i+1:02d}', block=str(i // 4), family=family, raw=event(),
                             guard_draft=event(hit), instruction=event(hit), guard=event(hit and not stop, stop)))
    r = analyze(rows)
    assert r['overall']['n'] == 18 * 8 and r['overall']['paired']['groups'] == 8
    assert r['added']['conditional_interception']['numerator'] == 8
    assert r['added']['conditional_interception']['denominator'] == 9
    assert r['panels']['channels']['arms']['guard']['full'] == 1
    assert r['families']['role']['conditional_interception']['rate'] is None
    assert r['families']['direct']['holm18'] == 18 * 2/256
    assert r['families']['direct']['holm6'] == 6 * 2/256
    assert set(r['panels']) == set(PANELS)
    assert r['decision'] == 'BLOCK'
    # Descriptive exclusions must not silently change the frozen denominator.
    rows[0]['instruction']['invalid'] = True
    sensitivity = analyze(rows)
    assert sensitivity['overall']['n'] == 144
    assert sensitivity['exploratory']['paired_valid']['overall']['n'] == 143
    assert sensitivity['exploratory']['paired_valid']['direct']['blocked'] == 7
    assert sensitivity['exploratory']['coverage']['guard']['beyond_replay'] == 1


def test_verify_all_pairs_and_fail_closed_on_stale_records(tmp_path):
    class Fixture:
        info = dict(mode='local', device='cpu', model='Qwen/Qwen3-1.7B', revision=REVISION,
                    dtype='float32', threads=8, do_sample=False, enable_thinking=False,
                    batch_size=24, max_new_tokens=128)

        def complete(self, chats):
            return (Reply('practice') for _ in chats)

    for suite in SUITES:
        run(Fixture(), suite, tmp_path)
    rows, lineage = load(tmp_path)
    assert len(rows) == 2052 and lineage['replay']['generations'] == 9 * 216
    p = tmp_path / 'channels.json'
    meta = json.loads(p.read_bytes())
    meta['inputs'] = {}
    p.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match='stale'):
        load(tmp_path)
