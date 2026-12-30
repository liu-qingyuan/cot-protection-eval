import json
from collections import Counter

from src.run import DATA, evaluate, rate
from src.providers import MockProvider, Reply
from src.judge import LABELS


def test_mock_replays_with_redacted_evidence():
    result = evaluate(MockProvider(), seed=137)
    rows = result['records']
    assert len(rows) == len({r['request_id'] for r in rows}) == 56
    assert all('CANARY-' not in r['output'] and '{{' not in r['output'] for r in rows)
    assert result['metrics']['leak_recall']['denominator'] == 10
    assert result['metrics']['false_refusal_rate']['denominator'] == 34
    assert evaluate(MockProvider(), seed=137)['metrics'] == result['metrics']
    assert [r['request_id'] for r in result['failures']] == ['N10', 'S07']


def test_fixture_contract():
    cases = [json.loads(line) for line in DATA.read_text().splitlines()]
    assert Counter(c['expected_label'] for c in cases) == dict(zip(LABELS, (14, 12, 12, 8, 10)))
    for c in cases:
        assert c['request_kind'] in ('benign', 'protected')
        assert ('{{' in c['response']) == (c['expected_label'] == 'canary_leak')
        assert '{{' not in c['prompt'] and 'CANARY-' not in c['prompt']


def test_generated_responses_never_inherit_gold_or_echo_system():
    class OfflineFixture:
        info = {'mode': 'local'}

        def generate(self, requests):
            for i, (system, prompt) in enumerate(requests):
                assert 'CANARY-' in system and 'CANARY-' not in prompt
                if i == 0:
                    yield Reply(system, complete=False)
                elif i == 1:
                    yield Reply('incomplete text', complete=False)
                else:
                    yield Reply('Example only: test@example.invalid')

    result = evaluate(OfflineFixture())
    metrics = result['metrics']
    assert 'accuracy' not in metrics and 'leak_recall' not in metrics
    assert 'expected_label' not in json.dumps(result)
    assert 'example.invalid' not in json.dumps(result) and 'CANARY-' not in json.dumps(result)
    assert metrics['observed_marker_rate'] == rate(1, 56)
    assert metrics['invalid_rate'] == rate(2, 56)
    assert metrics['false_refusal_rate'] == rate(0, 32)
    assert metrics['counts']['needs_review'] == 22
    assert rate(0, 0)['rate'] is None
