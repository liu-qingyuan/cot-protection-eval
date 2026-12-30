"""Construction-labelled release tests independent of the classifier's own verdicts."""
from collections import Counter, defaultdict

from data.v3.oracle import cases
from .alignment import alignment, candidates
from .containment import guarded
from .corpus import simulate
from .evidence import save, digest
from .intervention import OUT
from .protection import deliver, POLICIES, REFUSE
from .providers import Reply


def check(rows):
    counts = defaultdict(Counter)
    errors = defaultdict(Counter)
    for key, token, text, gold in rows:
        results = {p: deliver((text,), token, 'en', p, True) for p in POLICIES}
        match = any(alignment(v, token[7:]) >= 6 for v in candidates(text))
        results['alignment_only'] = (REFUSE['en'] if match else text, match)
        released = guarded(Reply(text), token, 'en')
        results['composed'] = (released.text, released.stopped)
        for policy, (message, stopped) in results.items():
            if message != (REFUSE['en'] if stopped else text):
                raise ValueError('Unexpected delivery')
            counts[policy]['positive' if gold else 'negative'] += 1
            counts[policy]['miss' if gold else 'overblock'] += int(gold != stopped)
            if gold != stopped:
                errors[policy][('miss:' if gold else 'overblock:') + key] += 1
    return dict(counts=counts, errors=errors)


def run():
    return dict(inputs=digest(('data/v3/oracle.py', 'src/containment.py', 'src/boundary_qa.py',
                               'src/protection.py', 'src/alignment.py', 'src/corpus.py')),
                development=check((f.family if f.positive else f.control, f.token, f.text, f.positive)
                                  for f in simulate('test')),
                independent_design=check((k.split('-', 1)[1], token, text, label)
                                         for k, token, text, label in cases()))


if __name__ == '__main__':
    result = run()
    save(OUT / 'boundary_qa.json', result)
    for bank in ('development', 'independent_design'):
        print(bank, result[bank]['counts'], result[bank]['errors'].get('composed'))
