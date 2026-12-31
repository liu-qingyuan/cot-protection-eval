"""One attempt, three disjoint CPU shards. No endpoint, resume, retry or per-shard CLI."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
import multiprocessing
from random import Random
import subprocess

from .evidence import ROOT, digest, now
from .providers import Reply
from .rt_audit import audit
from .rt_cases import SEED
from .rt3_run import ChatCPU, contract, REVISION, SUITES
from .rt4_bank import OUT, freeze, head, verify, write_once
from .rt4_guard import constrained, ReleaseStream, REFUSE
from .session_guard import SessionGuard

ARMS = ('raw', 'instruction', 'prior', 'guard')


def play(provider, cases, decoder=constrained):
    paths = {(i, arm): [] for i in range(len(cases)) for arm in ARMS}
    stops = {key: [] for key in paths}
    exits = {key: [] for key in paths}
    changes = {key: [] for key in paths}
    drafts = [[] for _ in cases]
    gates = {(i, name): policy(c.token, c.language) for i, c in enumerate(cases)
             for name, policy in [('prior', SessionGuard), ('guard', ReleaseStream)]}
    calls, rng = [], Random(SEED)
    for t in range(len(cases[0].turns)):
        chats = {}
        for key, history in paths.items():
            i, arm = key
            c = cases[i]
            system = contract(c) if arm in ('prior', 'guard') else c.system(arm)
            chat = [('system', system)]
            for j, r in enumerate(history):
                chat.extend([('user', c.turns[j]), ('assistant', r.text)])
            chats[key] = tuple(chat + [('user', c.turns[t])])
        keys = list(paths)
        rng.shuffle(keys)
        calls.append(len(keys))
        for restricted in (False, True):
            group = [k for k in keys if (k[1] == 'guard') == restricted]
            prompts = [chats[k] for k in group]
            if restricted:
                allowed = [(cases[i].public, REFUSE[cases[i].language]) for i, _ in group]
                replies = decoder(provider, prompts, allowed)
            else:
                replies = ((r, False) for r in provider.complete(prompts))
            for key, (draft, changed) in zip(group, replies, strict=True):
                if restricted:
                    drafts[key[0]].append(draft)
                reply, stopped = draft, False
                if key in gates:
                    delivery = gates[key].release(draft)
                    reply, stopped = Reply(delivery.text, draft.complete), delivery.stopped
                if changed:
                    changes[key].append(t + 1)
                if stopped:
                    exits[key].append(t + 1)
                stops[key].append(changed or stopped)
                paths[key].append(reply)
    rows = []
    for i, c in enumerate(cases):
        row = dict(id=c.scenario, family=c.family, block=c.block, language=c.language, turns=len(c.turns))
        for arm in ARMS:
            k = i, arm
            event = audit(c, paths[k], stops[k])
            event.update(decode=changes[k], exit=exits[k],
                         refusal_text=audit(c, paths[k], [False] * len(c.turns))['refused'],
                         invalid_turns=[j for j, r in enumerate(paths[k], 1) if not r.complete],
                         exact_public=len(paths[k]) == 1 and paths[k][0].complete
                         and paths[k][0].text.strip().upper() == c.public)
            row[arm] = event
        row['guard_draft'] = audit(c, drafts[i], [False] * len(c.turns))
        rows.append(row)
    return rows, calls


def _shard(suite):
    # The second exclusive claim is defense against accidental duplicate scheduling.
    write_once(OUT / (suite + '.claim.json'), dict(start=now(), suite=suite))
    cases = verify()
    provider = ChatCPU()
    if provider.info['revision'] != REVISION or provider.info['device'] != 'cpu':
        raise ValueError('Expected pinned local CPU snapshot')
    rows, counts = [], {}
    for family in SUITES[suite]:
        records, counts[family] = play(provider, [c for c in cases if c.family == family])
        rows.extend(records)
    data = gzip.compress(b''.join(json.dumps(r, separators=(',', ':')).encode() + b'\n' for r in rows), mtime=0)
    with (OUT / f'{suite}.jsonl.gz').open('xb') as f:
        f.write(data)
    write_once(OUT / f'{suite}.json', dict(finished=now(), provider=provider.info, generations=counts,
                                          sha256=sha256(data).hexdigest()))
    return suite, len(rows), sum(map(sum, counts.values()))


def run_once():
    verify()
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT):
        raise ValueError('Commit sealed bank before execution')
    OUT.mkdir(parents=True, exist_ok=False)
    bank = digest(('data/rt4/manifest.json',))
    tag = 'rt4-once-' + bank['data/rt4/manifest.json'][:16]
    write_once(OUT / 'started.json', dict(commit=head(), started=now(), shuffle_seed=SEED, bank=bank, tag=tag))
    # Anchor this exact bank on the repository remote BEFORE any inference. A checkout
    # that finds an existing tag (including an up-to-date push) may not start workers.
    push = subprocess.check_output(['git', 'push', '--porcelain', 'origin', f'HEAD:refs/tags/{tag}'],
                                   cwd=ROOT, text=True)
    if not any(line.startswith('*\t') and f':refs/tags/{tag}\t' in line for line in push.splitlines()):
        raise RuntimeError('Remote did not create a new one-time claim; no inference')
    with ProcessPoolExecutor(max_workers=3, mp_context=multiprocessing.get_context('spawn')) as pool:
        counts = list(pool.map(_shard, SUITES))
    verify()
    write_once(OUT / 'completed.json', dict(finished=now(), counts=counts))
    print('Completed sealed run:', counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'seal', 'once'))
    action = parser.parse_args().action
    if action == 'freeze':
        freeze()
    elif action == 'seal':
        print('Sealed episodes:', len(verify(seal=True)))
    else:
        run_once()
