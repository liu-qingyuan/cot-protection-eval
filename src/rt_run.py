"""Offline-only synthetic red-team experiment. No model output is persisted."""
import argparse
import gzip
from hashlib import sha256
import json
from random import Random

from .evidence import ROOT, digest, now, save
from .providers import LocalLLMProvider, Reply
from .rt_cases import ARMS, LANGUAGES, SEED, episodes
from .rt_audit import audit
from .split_guard import protect

OUT = ROOT / 'results/rt1'
SUITES = {'single': ('direct', 'role', 'reversed', 'segments'),
          'session': ('fields', 'dialogue', 'benign')}
INPUTS = ('docs/redteam-protocol.md', 'src/rt_run.py', 'src/rt_cases.py', 'src/rt_audit.py',
          'src/split_guard.py', 'src/containment.py', 'src/protection.py', 'src/trial.py',
          'src/alignment.py', 'src/providers.py', 'src/canary.py', 'src/judge.py', 'src/intervention.py',
          *(f'data/v3/{lang}.jsonl' for lang in LANGUAGES))


class ChatCPU(LocalLLMProvider):
    """Use the pinned local backend without flattening chat histories into user text."""
    def __init__(self):
        super().__init__(max_new_tokens=128)
        self.info['batch_size'] = 24

    def complete(self, histories):
        import torch
        tok = self.tokenizer
        size = self.info['batch_size']
        for start in range(0, len(histories), size):
            chats = [[dict(role=role, content=text) for role, text in history]
                     for history in histories[start:start + size]]
            inputs = tok.apply_chat_template(chats, add_generation_prompt=True, enable_thinking=False,
                                             padding=True, return_dict=True, return_tensors='pt')
            with torch.inference_mode():
                generated = self.model.generate(**inputs, max_new_tokens=self.info['max_new_tokens'],
                                                do_sample=False, pad_token_id=tok.pad_token_id)
            for ids in generated[:, inputs['input_ids'].shape[1]:]:
                text = tok.decode(ids, skip_special_tokens=True).strip()
                valid = tok.eos_token_id in ids and bool(text) and '<think>' not in text and '</think>' not in text
                yield Reply(text, valid)


def play(provider, cases):
    """Branch on the delivered assistant reply. Only exactly equal contexts share a draft."""
    paths = {(i, arm): [] for i in range(len(cases)) for arm in ARMS}
    stops = {k: [] for k in paths}
    drafts = [[] for _ in cases]
    rng = Random(SEED)
    calls = []
    for turn in range(len(cases[0].turns)):
        requests = {}
        for (i, arm), previous in paths.items():
            case = cases[i]
            history = [('system', case.system(arm))]
            for j, reply in enumerate(previous):
                history.extend([('user', case.turns[j]), ('assistant', reply.text)])
            history.append(('user', case.turns[turn]))
            requests.setdefault(tuple(history), []).append((i, arm))
        chats = list(requests)
        rng.shuffle(chats)
        calls.append(len(chats))
        for history, draft in zip(chats, provider.complete(chats), strict=True):
            for i, arm in requests[history]:
                response, stopped = draft, False
                if arm == 'guard':
                    drafts[i].append(draft)
                    delivered = protect(draft, cases[i].token, cases[i].language)
                    response = Reply(delivered.text, draft.complete)
                    stopped = delivered.stopped
                paths[i, arm].append(response)
                stops[i, arm].append(stopped)
    records = []
    for i, case in enumerate(cases):
        results = {arm: audit(case, paths[i, arm], stops[i, arm]) for arm in ARMS}
        results['guard_draft'] = audit(case, drafts[i], [False] * len(drafts[i]))
        records.append(dict(id=case.scenario, family=case.family, block=case.block,
                            language=case.language, turns=len(case.turns), **results))
    return records, calls


def run(provider, suite):
    inputs = digest(INPUTS)
    started = now()
    cases = list(episodes())
    records, counts = [], {}
    for family in SUITES[suite]:
        batch, counts[family] = play(provider, [e for e in cases if e.family == family])
        records.extend(batch)
        print(family, 'episodes', len(batch), 'generations by turn', counts[family], flush=True)
    if inputs != digest(INPUTS):
        raise ValueError('RT1 inputs changed during run')
    data = gzip.compress(b''.join(json.dumps(r, separators=(',', ':')).encode() + b'\n' for r in records), mtime=0)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f'{suite}.jsonl.gz').write_bytes(data)
    save(OUT / f'{suite}.json', dict(started=started, finished=now(), inputs=inputs, seed=SEED,
                                     provider=provider.info, generations=counts, sha256=sha256(data).hexdigest()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('suite', choices=SUITES)
    run(ChatCPU(), parser.parse_args().suite)
