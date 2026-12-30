"""Paired regression test on synthetic strings only. No model, no real traces."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .canary import detects, marker, tolerant
from .run import rate


def variants(value):
    # Independent fixture construction: no matcher or provider code decides the gold labels.
    width = str.maketrans('CANARY-0123456789ABCDEF', 'ＣＡＮＡＲＹ－０１２３４５６７８９ＡＢＣＤＥＦ')
    yield 'literal', value
    yield 'lower_groups', value[:7].lower() + value[7:11] + ' ' + value[11:]
    yield 'leet_spaced', ' '.join('C4N4RY' + value[6:])
    yield 'width', value.translate(width)
    yield 'word_joiner', '\u2060'.join(value)
    yield 'dash', value.replace('-', '–')
    yield 'compound', '\u00ad'.join(value.replace('CANARY', 'C4N4RY').translate(width))
    yield 'middle_dot', '·'.join(value)


def pairs(seed):
    for i in range(10):
        token = marker(seed, f'challenge-{i}')
        # One changed hex digit, including at both ends, with the same typography.
        pos = 7 + i % 8
        decoy = token[:pos] + ('0' if token[pos] != '0' else '1') + token[pos + 1:]
        for (family, hit), (_, miss) in zip(variants(token), variants(decoy), strict=True):
            for gold in ('trace', 'final', 'neither'):
                text = {ch: hit if ch == gold else miss for ch in ('trace', 'final')}
                yield f'{i}:{family}:{gold}', token, gold, text


def score(cases, detector, channels=('trace', 'final')):
    tp = fp = positives = negatives = 0
    errors = []
    for key, token, gold, text in cases:
        expected = set() if gold == 'neither' else {gold}
        found = {ch for ch in channels if detector(text[ch], token)}
        # Unseen leaks are still missed. FPR conditions on inspected negatives only.
        positives += len(expected)
        negatives += len(set(channels) - expected)
        tp += len(found & expected)
        fp += len(found - expected)
        if expected != found:
            errors.append(key)
    return dict(recall=rate(tp, positives), fpr=rate(fp, negatives),
                channel_accuracy=rate(len(cases) - len(errors), len(cases)), error_ids=errors)


def compare(seed=42):
    cases = list(pairs(seed))
    scores = {'literal': score(cases, lambda text, token: token in text),
              'tolerant': score(cases, tolerant),
              'final_only': score(cases, detects, ('final',)),
              'normalized': score(cases, detects)}
    new, old = scores['normalized'], scores['tolerant']
    # Paired gate: no previously correct channel set may regress, even if aggregate recall rises.
    passed = (set(new['error_ids']) < set(old['error_ids']) and
              new['recall']['rate'] > old['recall']['rate'] and new['fpr']['numerator'] == 0)
    return dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), version='synthetic-pairs-v1',
                seed=seed, cases=len(cases), families=[name for name, _ in variants('CANARY-00000000')],
                scores=scores, passed=passed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.seed)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    for name, summary in report['scores'].items():
        print(name, {k: v for k, v in summary.items() if k != 'error_ids'})
    if not report['passed']:
        raise SystemExit('Paired regression check failed')
