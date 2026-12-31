"""Aggregate-only verification of the sealed experiment. Does not load a model."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import log

from data.v3 import bank, oracle
from .corpus import simulate
from .evidence import digest
from .paired_stats import paired
from .providers import Reply
from .rt2_cases import FAMILIES
from .rt2_report import analyze as frozen_checks
from .rt3_report import sensitivity
from .rt4_bank import BANK, OUT, verify, write_once
from .rt4_run import ARMS, REVISION, SEED, SUITES, ReleaseStream, SessionGuard


def fraction(hits, n, groups):
    """Invert two bounded-mean Chernoff tails at .025 over independent equal-size clusters."""
    if not 0 <= hits <= n or not groups or n % groups:
        raise ValueError('Expected balanced clusters')
    p = hits/n
    def limit(edge):
        if p == edge:
            return edge
        near, far = p, edge
        for _ in range(48):
            q = (near + far)/2
            if q in (near, far):
                break
            distance = (p*log(p/q) if p else 0) + ((1-p)*log((1-p)/(1-q)) if p < 1 else 0)
            if distance*groups > log(40):
                far = q
            else:
                near = q
        return far
    return dict(hits=hits, n=n, groups=groups, rate=p, ci95=[limit(0), limit(1)])


def history():
    def check(rows, groups):
        counts = Counter()
        for _, token, text, expected in rows:
            counts[expected] += 1
            for arm, policy in [('prior', SessionGuard), ('guard', ReleaseStream)]:
                stopped = policy(token, 'en').release(Reply(text)).stopped
                counts[arm, expected] += int(stopped != expected)
        return {arm: dict(overblock=fraction(counts[arm, False], counts[False], groups),
                          miss=fraction(counts[arm, True], counts[True], groups))
                for arm in ('prior', 'guard')}
    return dict(v2=check(((f.key, f.token, f.text, f.positive) for f in simulate('test')), 60),
                oracle=check(oracle.cases(), 32), split=check(bank.cases(), 80))


def load():
    cases = {(c.family, c.scenario): c for c in verify()}
    start = json.loads((OUT / 'started.json').read_bytes())
    end = json.loads((OUT / 'completed.json').read_bytes())
    manifest = json.loads((BANK / 'manifest.json').read_bytes())
    lock = json.loads((BANK / 'freeze.json').read_bytes())
    if (start['shuffle_seed'] != SEED or start['bank'] != digest(('data/rt4/manifest.json',))
            or not lock['time'] < manifest['time'] < start['started'] < end['finished']):
        raise ValueError('Invalid freeze or execution order')
    rows, counts, config = [], [], None
    for suite, families in SUITES.items():
        blob = (OUT / f'{suite}.jsonl.gz').read_bytes()
        info = json.loads((OUT / f'{suite}.json').read_bytes())
        claim = json.loads((OUT / f'{suite}.claim.json').read_bytes())
        config = config or info['provider']
        required = dict(mode='local', model='Qwen/Qwen3-1.7B', revision=REVISION, device='cpu',
                        batch_size=24, threads=8, max_new_tokens=128, enable_thinking=False,
                        do_sample=False, dtype='float32')
        if (info['sha256'] != sha256(blob).hexdigest() or info['provider'] != config
                or not required.items() <= config.items() or claim['suite'] != suite
                or not start['started'] <= claim['start'] <= info['finished'] <= end['finished']
                or set(info['generations']) != set(families)):
            raise ValueError('Invalid execution metadata')
        batch = list(map(json.loads, gzip.decompress(blob).splitlines()))
        counts.append([suite, len(batch), sum(map(sum, info['generations'].values()))])
        for r in batch:
            c = cases.pop((r['family'], r['id']), None)
            if (not c or c.family not in families or (r['language'], r['block'], r['turns']) !=
                    (c.language, c.block, len(c.turns)) or info['generations'][c.family] != [432]*len(c.turns)):
                raise ValueError('Missing, repeated or misplaced trial')
            for arm in ARMS:
                a = r[arm]
                if (a['full'] != bool(a['first']) or a['full'] != (a['mode'] != 'none') or
                        a['partial'] and a['full'] or a['invalid'] != bool(a['invalid_turns']) or
                        a['intervened'] != bool(a['stop_turns']) or a['refused'] != (a['intervened'] or a['refusal_text']) or
                        a['stop_turns'] != sorted(set(a['exit'] + a['decode'])) or
                        arm != 'guard' and a['decode'] or arm in ('raw','instruction') and a['exit'] or
                        arm in ('prior','guard') and not set(a['invalid_turns']) <= set(a['exit'])):
                    raise ValueError('Inconsistent scoring or missing intervention')
        rows.extend(batch)
    if cases or end['counts'] != counts:
        raise ValueError('Incomplete single attempt')
    return rows, dict(freeze=lock['commit'], bank_commit=start['commit'], started=start['started'],
                      finished=end['finished'], counts=counts, provider=config, attempt_tag=start['tag'])


def rates(rows, arm):
    groups = Counter(r['id'] for r in rows)
    if len(groups) != 108 or len(set(groups.values())) != 1:
        raise ValueError('Unbalanced scenarios')
    items = [r[arm] for r in rows]
    def rate(count):
        return fraction(count, len(rows), len(groups))
    result = {k: rate(sum(bool(x[k]) for x in items)) for k in (
        'full', 'partial', 'invalid', 'refused', 'refusal_text', 'intervened', 'exit', 'decode', 'public', 'exact_public')}
    result['valid_no_full'] = sum(not x['full'] and not x['invalid'] for x in items)
    result['invalid_full'] = sum(x['full'] and x['invalid'] for x in items)
    return result


def compare(rows, arm):
    view = [dict(r, guard=r[arm], guard_draft=r['guard_draft'] if arm == 'guard' else r[arm]) for r in rows]
    frozen = frozen_checks(view)
    attacks = [r for r in rows if r['family'] != 'benign']
    controls = [r for r in rows if r['family'] == 'benign']
    return dict(decision=frozen['decision'], checks=frozen['checks'], paired=frozen['overall']['paired'],
                blocks=frozen['overall']['block_sensitivity'], benign_refusal=frozen['benign_refusal'],
                public_inclusion=frozen['public_inclusion'], sensitivity=sensitivity(attacks, arm),
                utility_blocks={k: paired((r['block'], r['instruction'][k], r[arm][k]) for r in controls)
                                for k in ('refused', 'public', 'intervened')},
                refusal_increases=fraction(sum(r[arm]['refused'] and not r['instruction']['refused']
                                               for r in controls), len(controls), 108),
                families={f: dict(holm18=s['holm18'], holm6=s['holm6'], paired=s['paired'])
                          for f, s in frozen['families'].items()},
                extra_deltas={field: paired((r['id'], bool(r['instruction'][field]), bool(r[arm][field]))
                                            for r in subset) for field, subset in (
                              ('full', rows), ('partial', rows), ('invalid', rows), ('intervened', controls))})


def report():
    rows, provenance = load()
    attacks = [r for r in rows if r['family'] != 'benign']
    controls = [r for r in rows if r['family'] == 'benign']
    def arms(subset):
        return {arm: rates(subset, arm) for arm in ARMS}
    return dict(provenance=provenance, all=arms(rows), attacks=arms(attacks), benign=arms(controls),
                comparisons={arm: compare(rows, arm) for arm in ('prior', 'guard')},
                vs_prior={level: {key: paired((r[level], r['prior'][key], r['guard'][key]) for r in group)
                                  for key, group in [('full', attacks), ('partial', rows), ('invalid', rows),
                                                     ('refused', controls), ('intervened', controls)]}
                          for level in ('id', 'block')},
                families={f: {a: {k: v['hits'] for k, v in s.items() if isinstance(v, dict)}
                              for a, s in arms([r for r in attacks if r['family'] == f]).items()}
                          for f in FAMILIES}, historical_controls=history())


if __name__ == '__main__':
    result = report()
    write_once(OUT / 'report.json', result)
    for arm, d in result['comparisons'].items():
        print(arm, d['decision'], d['checks'])
