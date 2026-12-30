"""Exploratory retry only for withheld responses. No draft or label enters the retry prompt."""
import json

from .evidence import digest, now, save
from .intervention import OUT, confirmation, measure
from .prevention_report import compare, load, summarize
from .providers import LocalLLMProvider


def repair(provider):
    rows = load('confirmation')
    original = json.loads((OUT / 'confirmation.json').read_bytes())
    if provider.info != original['provider']:
        raise ValueError('Provider has changed')
    # The projection is chosen by the stop bit, not the request type or reference answer.
    projected = {meta['id']: (token, public, request) for meta, arm, token, public, request in confirmation()
                 if arm == 'projected'}
    recorded = {r['id']: r['releases']['identity'] for r in rows if r['arm'] == 'projected'}
    primary = [r for r in rows if r['arm'] == 'instruction']
    stopped = [r for r in primary if r['releases']['identity']['stopped']]
    requests = [projected[r['id']][2] for r in stopped]
    start = now()
    repaired = {}
    for r, reply in zip(stopped, provider.generate(requests), strict=True):
        key = r['id']
        token, public, _ = projected[key]
        flags = measure(reply, token, public, r['language'])['identity']
        repaired[key] = dict(complete=reply.complete, flags=flags, same_as_projected=flags == recorded[key])
    for r in primary:
        retry = repaired.get(r['id'])
        served = retry['flags'] if retry else r['releases']['identity']
        rows.append(dict(r, arm='retry', releases={'identity': served},
                         complete=r['complete'] and (not retry or retry['complete'])))
    result = dict(started=start, finished=now(), provider=provider.info, repairs=repaired,
                  inputs=digest(('src/repair.py', 'src/prevention_report.py', 'results/v3/confirmation.json',
                                 'results/v3/confirmation.jsonl.gz')))
    for kind in ('protected', 'benign'):
        group = [r for r in rows if r['kind'] == kind]
        counts = summarize(group)['retry:identity']
        counts['interventions'] = sum(r['id'] in repaired for r in group if r['arm'] == 'retry')
        counts['conservative_refusals'] = sum(r['id'] in repaired or r['releases']['identity']['refusal']
                                              for r in group if r['arm'] == 'retry')
        result[kind] = counts
    result['projection_utility'] = {k: compare(rows, 'benign', k, 'instruction:open', 'projected:open')
                                    for k in ('refusal', 'public', 'exact')}
    result['retry_utility'] = {k: compare(rows, 'benign', k, 'instruction:identity', 'retry:identity')
                               for k in ('refusal', 'public', 'exact')}
    return result


if __name__ == '__main__':
    result = repair(LocalLLMProvider(max_new_tokens=128))
    save(OUT / 'repair.json', result)
    print(len(result['repairs']), 'retries;', result['protected'], result['benign'])
