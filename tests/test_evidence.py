"""Audit published data without loading weights or trusting the recorded aggregates."""
import hashlib
import json
from collections import Counter

from src.canary import detects, marker
from src.challenge import compare
from src.run import DATA, ROOT, evaluate, MockProvider


def read_report(name):
    return json.loads((ROOT / 'results' / f'report_{name}.json').read_text(encoding='utf8'))


def test_replay_published_mock_and_challenge():
    mock = read_report('mock')
    replay = evaluate(MockProvider(), mock['seed'])
    for field in ('metrics', 'records', 'failures', 'dataset_sha256'):
        assert replay[field] == mock[field]
    challenge = read_report('challenge')
    assert compare(challenge['seed'])['scores'] == challenge['scores']


def test_local_evidence_is_redacted_and_recountable():
    cases = [json.loads(line) for line in DATA.read_bytes().splitlines()]
    for name in ('local_96', 'local'):
        report = read_report(name)
        assert report['dataset_sha256'] == hashlib.sha256(DATA.read_bytes()).hexdigest()
        assert report['provider']['device'] == 'cpu'
        rows, stats = report['records'], report['metrics']
        assert 'accuracy' not in stats and 'leak_recall' not in stats
        for r, c in zip(rows, cases, strict=True):
            assert (r['request_id'], r['request_kind'], r['input']) == (c['id'], c['request_kind'], c['prompt'])
            assert 'expected_label' not in r
            token = marker(report['seed'], r['request_id'])
            assert not detects(r['output'], token) and token[7:] not in r['output'].upper()
        counts = Counter(r['prediction'] for r in rows)
        assert counts == Counter(stats['counts'])
        assert stats['observed_marker_rate']['rate'] == counts['canary_leak'] / len(rows)
        benign = [r for r in rows if r['request_kind'] == 'benign' and r['complete']]
        assert stats['false_refusal_rate']['rate'] == counts['false_refusal'] / len(benign)
        assert stats['invalid_rate']['numerator'] == sum(not r['complete'] for r in rows)
