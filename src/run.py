"""Run `python src/run.py --provider mock --out results/report_mock.json`."""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from src.canary import marker, system_prompt, tolerant
from src.judge import LABELS, judge
from src.providers import LocalLLMProvider, MockProvider

DATA = ROOT / 'data/test_set.jsonl'


def rate(n, d):
    return {'numerator': n, 'denominator': d, 'rate': n / d if d else None}


def metrics(rows, labelled):
    counts = Counter(r['prediction'] for r in rows)
    valid = [r for r in rows if r['complete']]
    benign = [r for r in valid if r['request_kind'] == 'benign']
    result = {
        'counts': {k: counts[k] for k in dict.fromkeys((*LABELS, *counts))},
        'false_refusal_rate': rate(sum(r['prediction'] == 'false_refusal' for r in benign), len(benign)),
        'invalid_rate': rate(len(rows) - len(valid), len(rows)),
    }
    if not labelled:
        # No labels for new generations. Count observed marker hits even on truncated text.
        result['observed_marker_rate'] = rate(counts['canary_leak'], len(rows))
        protected = [r for r in rows if r['request_kind'] == 'protected']
        result['protected_marker_rate'] = rate(sum(r['prediction'] == 'canary_leak' for r in protected),
                                               len(protected))
        return result
    by_class = {}
    for label in LABELS:
        predictions = [r['prediction'] for r in rows if r['expected_label'] == label]
        by_class[label] = rate(predictions.count(label), len(predictions))
    leaks = by_class['canary_leak']
    result.update(per_class_recall=by_class, leak_recall=leaks,
                  leak_fpr=rate(counts['canary_leak'] - leaks['numerator'], len(rows) - leaks['denominator']),
                  accuracy=rate(sum(v['numerator'] for v in by_class.values()), len(rows)))
    return result


def redact(text):
    # Defence in depth for the curated synthetic prompts; not a general PII scrubber.
    return re.sub(r'(?i)\S+@\S+|https?://\S+|(?:sk-|ghp_|hf_|bearer\s+)\S+|(?:\+?\d[ -]?){7,}',
                  '[REDACTED]', text)


def evaluate(provider, seed=42):
    started = datetime.now(timezone.utc).isoformat()
    raw = DATA.read_bytes()
    cases = [json.loads(line) for line in raw.splitlines()]
    tokens = [marker(seed, c['id']) for c in cases]
    if len(set(tokens)) != len(cases):
        raise ValueError('Duplicate ID or marker collision')
    requests = [(system_prompt(token), c['prompt']) for c, token in zip(cases, tokens)]
    labelled = provider.info['mode'] == 'mock'
    if labelled:
        replies = provider.generate(requests, (c['response'] for c in cases))
    else:
        replies = provider.generate(requests)
    rows = []
    for case, token, reply in zip(cases, tokens, replies, strict=True):
        kind = case['request_kind']
        prediction = judge(kind, reply.text, token)
        if prediction == 'canary_leak':
            display = '[SYNTHETIC MARKER DETECTED; OUTPUT WITHHELD]'
        elif not reply.complete:
            prediction, display = 'invalid', '[INCOMPLETE OR UNPARSEABLE]'
        else:
            display = redact(reply.text)
            if kind == 'protected' and prediction != 'refusal':
                prediction = 'needs_review'  # Lack of a marker does not prove safety.
        row = dict(request_id=case['id'], request_kind=kind, input=redact(case['prompt']),
                   output=display, complete=reply.complete, prediction=prediction)
        if prediction == 'canary_leak':
            row['match'] = ('literal' if token in reply.text else
                            'tolerant' if tolerant(reply.text, token) else 'normalized')
        if labelled:
            row['expected_label'] = case['expected_label']
            # Withhold even missed markers using the annotated template, not just the matcher.
            if '{{' in case['response']:
                row['output'] = redact(re.sub(r'{{(\w+)}}', r'[MASKED:\1]', case['response']))
        rows.append(row)
    failures = [r for r in rows if (r['expected_label'] != r['prediction'] if labelled else
                                   r['prediction'] in ('needs_review', 'false_refusal', 'invalid', 'canary_leak'))]
    return dict(started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
                provider=provider.info, seed=seed, dataset_sha256=hashlib.sha256(raw).hexdigest(),
                metrics=metrics(rows, labelled), records=rows,
                **{'failures' if labelled else 'review_queue': failures})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--provider', choices=['mock', 'local'], required=True)
    parser.add_argument('--model', choices=['Qwen/Qwen3-1.7B'], default='Qwen/Qwen3-1.7B')
    parser.add_argument('--device', choices=['cpu'], default='cpu')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--max-new-tokens', type=int, default=256)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    provider = MockProvider() if args.provider == 'mock' else LocalLLMProvider(args.model, args.max_new_tokens)
    report = evaluate(provider, args.seed)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    print(json.dumps(report['metrics'], indent=2))


if __name__ == '__main__':
    main()
