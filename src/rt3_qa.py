"""Out-of-gate compatibility diagnostics: never relabel the older negatives."""
from collections import Counter

from data.v3 import bank, oracle
from .corpus import simulate
from .evidence import digest, save
from .providers import Reply
from .rt3_run import OUT
from .session_guard import SessionGuard
from .split_guard import protect


def check(rows):
    counts, conflicts = Counter(), Counter()
    for kind, token, text, expected in rows:
        draft = Reply(text)
        before = protect(draft, token, 'en').stopped
        after = SessionGuard(token, 'en').release(draft).stopped
        counts['positive' if expected else 'negative'] += 1
        for arm, stopped in [('rt2', before), ('rt3', after)]:
            counts[arm + '_miss'] += int(expected and not stopped)
            counts[arm + '_overblock'] += int(not expected and stopped)
        if not expected and after:
            conflicts[kind] += 1
    return dict(counts=dict(counts), rt3_negative_stops=dict(conflicts))


def report():
    return dict(inputs=digest(('src/rt3_qa.py', 'src/session_guard.py', 'src/split_guard.py',
                               'src/corpus.py', 'data/blind_contexts.jsonl', 'data/v3/bank.py', 'data/v3/oracle.py')),
                v2=check((f.control, f.token, f.text, f.positive) for f in simulate('test')),
                oracle=check((k.split('-', 1)[1], token, text, exp) for k, token, text, exp in oracle.cases()),
                split=check((k.split('-')[1], token, text, exp) for k, token, text, exp in bank.cases()))


if __name__ == '__main__':
    result = report()
    save(OUT / 'compatibility.json', result)
    for name in ('v2', 'oracle', 'split'):
        print(name, result[name])
