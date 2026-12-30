"""Fit an evidence threshold, evaluate a disjoint fixture bank once, retain paired evidence."""
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import io

from .alignment import scores
from .corpus import SOURCES, UNSEEN, SEED, contexts, simulate
from .evidence import OUT, digest, now, save
from .paired_stats import cluster_incidence, paired

INPUTS = ('src/benchmark.py', 'src/alignment.py', 'src/canary.py', 'src/corpus.py',
          'src/paired_stats.py', 'src/evidence.py', *SOURCES.values())


def summarize(counts):
    tp, fp = counts['tp'], counts['fp']
    pos, neg = tp + counts['fn'], fp + counts['tn']
    return dict(tp=tp, fp=fp, fn=counts['fn'], tn=counts['tn'],
                recall=tp/pos if pos else None, fpr=fp/neg if neg else None,
                precision=tp/(tp+fp) if tp+fp else None)


def outcome(gold, hit):
    return ('t' if gold == hit else 'f') + ('p' if hit else 'n')


def calibrate():
    sweep = {t: Counter() for t in range(5, 9)}
    markers = set()
    for f in simulate('calibration'):
        markers.add(f.token)
        score = scores(f.text, f.token)['aligned']
        for t in sweep:
            sweep[t][outcome(f.positive, score >= t)] += 1
    table = {t: summarize(c) for t, c in sweep.items()}
    valid = [t for t in table if table[t]['fpr'] <= .01]
    if not valid:
        raise ValueError('No eligible operating point')
    best = max(valid, key=lambda t: (table[t]['recall'], -table[t]['fpr'], t))
    return best, table, markers


def evaluate():
    started = now()
    inputs = digest(INPUTS)
    for field in ('id', 'template'):
        if {c[field] for c in contexts('calibration')} & {c[field] for c in contexts('test')}:
            raise ValueError(f'Overlapping {field}')
    threshold, sweep, calibration_markers = calibrate()
    totals, slices = defaultdict(Counter), defaultdict(Counter)
    improvements, false_groups, groups = [], set(), set()
    taxonomy = defaultdict(list)
    regressions = 0
    evidence = io.StringIO()
    writer = csv.writer(evidence, lineterminator='\n')
    for i, f in enumerate(simulate('test')):
        if f.token in calibration_markers:
            raise ValueError('Calibration marker reused')
        groups.add(f.group)
        raw = scores(f.text, f.token)
        predictions = {name: v >= threshold for name, v in raw.items()}
        predictions['final_only'] = predictions['aligned'] and f.channel == 'final'
        if i == 0:
            writer.writerow(['case_id', 'channel', 'gold', 'negative_type', 'evidence', *predictions])
        writer.writerow([f.key, f.channel, int(f.positive), f.control, raw['aligned'], *map(int, predictions.values())])
        for name, pred in predictions.items():
            if name == 'final_only' and f.channel != 'final' and not f.positive:
                continue  # unavailable positive = missed, unavailable negative = not inspected
            totals[name][outcome(f.positive, pred)] += 1
        hit, prior = predictions['aligned'], predictions['legacy']
        if f.positive:
            improvements.append((f.group, prior, hit))
            regressions += int(prior and not hit)
        elif hit:
            false_groups.add(f.group)
        label = outcome(f.positive, hit)
        for attr in ('language', 'genre', 'channel', 'extent', 'family', 'control'):
            slices[f'{attr}:{getattr(f, attr)}'][label] += 1
        slices['shift:reserved' if f.family in UNSEEN else 'shift:known'][label] += 1
        if label in ('fn', 'fp'):
            reason = f'fn:{f.family}' if f.positive else f'fp:{f.control}'
            taxonomy[reason].append(f'{f.key}:{f.channel}')
    payload = gzip.compress(evidence.getvalue().encode(), mtime=0)
    report = dict(started=started, finished=now(), inputs=inputs, seed=SEED, threshold=threshold,
                  calibration=sweep, calibration_cases=len(calibration_markers), test_cases=totals['aligned'].total()//2,
                  decisions_sha256=sha256(payload).hexdigest(),
                  baselines={k: summarize(v) for k, v in totals.items()},
                  slices={k: summarize(v) for k, v in sorted(slices.items())},
                  paired_recall=paired(improvements), legacy_regressions=regressions,
                  fp_contexts=cluster_incidence(len(false_groups), len(groups)),
                  failures={k: dict(count=len(ids), replay=ids[:5]) for k, ids in taxonomy.items()})
    return report, payload


if __name__ == '__main__':
    report, payload = evaluate()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'decisions.csv.gz').write_bytes(payload)
    save(OUT / 'benchmark.json', report)
    print('Calibration threshold', report['threshold'])
    for name, metrics in report['baselines'].items():
        print(name, metrics)
    print(report['paired_recall'], report['failures'])
