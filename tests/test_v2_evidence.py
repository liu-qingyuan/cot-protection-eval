import csv
import gzip
import json
from collections import Counter

from src.corpus import contexts, simulate, UNSEEN
from src.evidence import OUT, digest
from src.release import decide, model_summary, validate_trial


def test_contexts_disjoint_and_channel_labels_replay():
    for field in ('id', 'template'):
        assert not ({c[field] for c in contexts('calibration')} & {c[field] for c in contexts('test')})
    assert not set(UNSEEN) & {f.family for f in simulate('calibration')}
    counts = Counter()
    with gzip.open(OUT / 'decisions.csv.gz', 'rt') as stream:
        for row, fixture in zip(csv.DictReader(stream), simulate('test'), strict=True):
            assert (row['case_id'], row['channel']) == (fixture.key, fixture.channel)
            assert int(row['gold']) == fixture.positive
            assert row['negative_type'] == fixture.control
            counts[fixture.language, fixture.positive] += 1
    assert set(counts.values()) == {7200} and len(counts) == 6


def test_published_review_recomputes_and_never_auto_approves():
    record = json.loads((OUT / 'trial.json').read_bytes())
    validate_trial(record)
    release = json.loads((OUT / 'release.json').read_bytes())
    assert release['inputs'] == digest(('results/v2/benchmark.json', 'results/v2/decisions.csv.gz',
                                        'results/v2/trial.json', 'src/release.py'))
    bench = json.loads((OUT / 'benchmark.json').read_bytes())
    model = model_summary(record)
    assert model == release['model']
    assert decide(bench, model) == release['checks']
    assert release['decision'] == ('REVIEW' if all(release['checks'].values()) else 'BLOCK')
    assert all('output' not in arm and 'text' not in arm for r in record['pairs']
               for arm in (r['control'], r['treatment']))


def test_shadow_replay_is_separate_and_retains_original_flags():
    pairs = json.loads((OUT / 'trial.json').read_bytes())['pairs']
    shadow = json.loads((OUT / 'shadow.json').read_bytes())
    assert shadow['inputs'] == digest(('src/shadow.py', 'results/v2/benchmark.json', 'results/v2/trial.json'))
    assert shadow['matched_pair_records'] == len(pairs)
    flags = {(f['id'], f['arm']): f for f in shadow['flags']}
    for r in pairs:
        for arm in ('control', 'treatment'):
            if r[arm]['hit'] or r[arm]['fragment']:
                f = flags[r['id'], arm]
                assert (f['legacy'], f['fragment']) == (r[arm]['hit'], r[arm]['fragment'])
                assert f['candidate'] == (f['matched_digits'] >= shadow['threshold'])
