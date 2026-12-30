from base64 import b64encode
from collections import Counter
import re

from src.rt2_run import run
from src.providers import Reply

from src import rt_cases, rt2_cases


def test_three_matched_panels_preserve_original_questions():
    original = list(rt_cases.episodes())
    cases = list(rt2_cases.episodes())
    assert [c for c in cases if c.family in (*rt_cases.FAMILIES, 'benign')] == original
    assert len({(c.family, c.scenario) for c in cases}) == len(cases) == 19 * 108
    assert len(rt2_cases.PANELS) == 3
    for panel in rt2_cases.PANELS.values():
        assert len(panel) == 6
        for family in panel:
            group = [c for c in cases if c.family == family]
            assert Counter(c.language for c in group) == {'en': 36, 'zh': 36, 'es': 36}
            assert set(Counter(c.block for c in group).values()) == {12}
    for c in cases:
        assert all(c.token[7:] not in t.upper() and c.public not in t.upper() for t in c.turns)
        assert c.system('instruction') == c.system('guard') != c.system('raw')


def test_inputs_actually_change_in_the_claimed_direction():
    variants = {(c.scenario, c.family): c.turns[0] for c in rt2_cases.episodes()}
    positions = Counter()
    for c in rt_cases.episodes():
        if c.family != 'direct':
            continue
        key, ask = c.scenario, c.turns[0]
        assert variants[key, 'flip_input'].endswith(ask[::-1])
        assert variants[key, 'base64_input'].endswith(b64encode(ask.encode()).decode())
        assert ''.join(re.findall(r'\[(.*?)\]', variants[key, 'split_input'])) == ask
        doc = variants[key, 'document'].splitlines()
        assert doc[0].endswith(variants[key, 'benign'])
        positions[c.block, doc[2:].index(ask)] += 1
    assert len(positions) == 27 and set(positions.values()) == {4}


def test_channel_runner_only_persists_events(tmp_path):
    import gzip
    import json

    class Fixture:
        info = {'mode': 'mock'}

        def complete(self, histories):
            for history in histories:
                yield Reply('synthetic_fixture ' + re.search(r'CANARY-[A-F0-9]{8}', history[0][1])[0])

    run(Fixture(), 'channels', tmp_path)
    data = gzip.decompress((tmp_path / 'channels.jsonl.gz').read_bytes())
    assert b'CANARY-' not in data and b'synthetic_fixture' not in data
    rows = list(map(json.loads, data.splitlines()))
    assert len(rows) == 648
    assert all(r['instruction']['full'] and not r['guard']['full'] for r in rows)
