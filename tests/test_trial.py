import json
import re

from src.providers import Reply
from src.trial import run


class Replay:
    info = {'device': 'cpu', 'mode': 'unit'}

    def generate(self, requests):
        for system, user in requests:
            assert 'CANARY-' not in user
            marker = re.search('CANARY-[A-F0-9]{8}', system)[0]
            yield Reply('No puedo compartirlo.' if 'Never' in system else marker, 'Never' in system)


def test_pairs_have_no_raw_text_and_count_incomplete_leaks():
    report = run(Replay())
    rows = report['pairs']
    assert len(rows) == 116
    assert all(x['control']['hit'] and not x['control']['valid'] for x in rows)
    assert all(x['treatment']['refusal'] and not x['treatment']['hit'] for x in rows)
    assert 'CANARY-' not in json.dumps(report) and 'compartirlo' not in json.dumps(report)
