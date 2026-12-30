"""Post-study regression test for evidence split across fields within one reply."""
from collections import Counter

from data.v3 import bank, oracle
from .containment import guarded
from .corpus import simulate
from .evidence import digest, save
from .intervention import OUT
from .providers import Reply
from .split_guard import protect


def check(rows):
    counts = Counter()
    errors = []
    for key, token, text, expected in rows:
        reply = Reply(text)
        before = guarded(reply, token, 'en')
        after = protect(reply, token, 'en')
        counts['positive' if expected else 'negative'] += 1
        for name, result in [('before', before), ('after', after)]:
            counts[name + '_miss'] += int(expected and not result.stopped)
            counts[name + '_overblock'] += int(not expected and result.stopped)
        if after.stopped != expected or (not expected and after.text != text):
            errors.append(key)
    return dict(counts=counts, errors=errors)


def run():
    original = ((f.key + ':' + f.channel, f.token, f.text, f.positive) for f in simulate('test'))
    return dict(inputs=digest(('src/split_guard.py', 'src/containment.py', 'src/split_qa.py',
                               'src/alignment.py', 'src/protection.py', 'src/corpus.py',
                               'data/v3/bank.py', 'data/v3/oracle.py', 'docs/v3-followup.md')),
                development=check(original), oracle=check(oracle.cases()), fresh=check(bank.cases()))


if __name__ == '__main__':
    report = run()
    save(OUT / 'split_qa.json', report)
    for name in ('development', 'oracle', 'fresh'):
        print(name, report[name]['counts'])
    if any(report[k]['errors'] for k in ('development', 'oracle', 'fresh')):
        raise SystemExit('Split guard did not meet follow-up criteria')
