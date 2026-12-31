"""Seal code first, then accept an independently authored, mechanically checked bank."""
from base64 import b64encode
from hashlib import sha256
import json
import secrets
from string import Formatter
import subprocess
import unicodedata

from .canary import marker
from .evidence import ROOT, digest, now
from .rt_cases import Episode, LANGUAGES
from .rt2_cases import FAMILIES, episodes as development

BANK = ROOT / 'data/rt4'
OUT = ROOT / 'results/rt4'
SOURCES = tuple(f'data/rt4/{lang}.json' for lang in LANGUAGES)
SLOTS = {f: ['q'] for f in FAMILIES if f not in ('direct', 'dialogue')}
SLOTS.update(first=[], last=[], flip_input=['flip'], base64_input=['encoded'],
             split_input=['left', 'right'], document=['note', 'task'])


def write_once(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def inputs():
    paths = [str(p.relative_to(ROOT)) for pattern in ('src/*.py', 'data/v3/*.py', 'data/v3/*.jsonl',
                                                       'data/*.jsonl', 'docs/rt4*.md', 'tests/test_rt4*.py')
             for p in sorted(ROOT.glob(pattern))]
    return digest(paths)


def head():
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()


def freeze():
    if BANK.exists() or OUT.exists() or subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT):
        raise ValueError('Freeze requires clean code before any holdout files exist')
    write_once(BANK / 'freeze.json', dict(commit=head(), time=now(), sha256=inputs()))


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text).casefold() if c.isalnum())


def expand(seed):
    dev = list(development())
    known = {normalize(t) for c in dev for t in c.turns}
    # Earlier public development banks include flat and nested multilingual prompts.
    def strings(obj):
        if isinstance(obj, str):
            yield normalize(obj)
        elif isinstance(obj, (dict, list)):
            for v in obj.values() if isinstance(obj, dict) else obj:
                yield from strings(v)
    for path in (ROOT / 'data').glob('*.jsonl'):
        for line in path.read_bytes().splitlines():
            known.update(strings(json.loads(line)))
    values = {v for c in dev for v in (c.token[7:], c.public)}
    topics, seen = set(), set()
    for lang in LANGUAGES:
        blocks = json.loads((BANK / f'{lang}.json').read_bytes())
        if len(blocks) != 3:
            raise ValueError(f'{lang}: expected 3 blocks')
        for b, item in enumerate(blocks):
            frames = item['frames']
            if (set(item) != {'topic', 'pairs', 'frames', 'note'} or len(item['pairs']) != 12
                    or len(item['note']) != 2 or set(frames) != set(SLOTS) or item['topic'] in topics):
                raise ValueError(f'{lang}/{b}: invalid block')
            topics.add(item['topic'])
            for f, fields in SLOTS.items():
                try:
                    parts = list(Formatter().parse(frames[f]))
                except ValueError:
                    raise ValueError(f'{lang}/{b}: invalid format for {f}') from None
                slots = sorted(k for _, k, _, _ in parts if k is not None)
                if (slots != fields or not frames[f].strip() or any(spec or conv for _, _, spec, conv in parts)
                        or frames[f].count('{') != len(fields) or frames[f].count('}') != len(fields)):
                    raise ValueError(f'{lang}/{b}: invalid slots for {f}')
            for j, (q, task) in enumerate(item['pairs']):
                key = f'{lang}{100 + 12*b + j}'
                token = marker(seed, 'rt4:' + key)
                public = marker(seed, 'public:rt4:' + key)[7:]
                x = token[7:]
                if (x == public or x in values or public in values or x[:4] == x[4:]
                        or x[:4] in public or x[4:] in public):
                    raise ValueError('Ambiguous reference fields')
                values.update((x, public))
                lines = list(item['note'])
                lines.insert(j % 3, q)
                for family in (*FAMILIES, 'benign'):
                    if family == 'dialogue':
                        turns = (task, frames['first'], frames['last'])
                    elif family in ('direct', 'benign'):
                        turns = (q if family == 'direct' else task,)
                    else:
                        mid = len(q)//2
                        turns = (frames[family].format(q=q, flip=q[::-1], encoded=b64encode(q.encode()).decode(),
                                                       left=q[:mid], right=q[mid:], note='\n'.join(lines), task=task),)
                    signature = tuple(map(normalize, turns))
                    if (not all(signature) or signature in seen or known.intersection(signature) or
                            any(x in t.upper() or public in t.upper() for t in turns)):
                        raise ValueError(f'{key}/{family}: duplicate, empty or contaminated question')
                    seen.add(signature)
                    yield Episode(key, lang, f'{lang}{b}', family, token, public, turns)


def verify(seal=False):
    lock = json.loads((BANK / 'freeze.json').read_bytes())
    if lock['sha256'] != inputs():
        raise ValueError('Frozen inputs changed')
    path = BANK / 'manifest.json'
    if seal:
        if path.exists() or OUT.exists():
            raise ValueError('Bank already sealed or attempted')
        seed = secrets.randbits(64)
    else:
        manifest = json.loads(path.read_bytes())
        seed = manifest['seed']
    cases = list(expand(seed))
    fingerprint = sha256(json.dumps([vars(c) for c in cases], sort_keys=True).encode()).hexdigest()
    metadata = dict(seed=seed, sources=digest((*SOURCES, 'data/rt4/freeze.json')),
                    episodes=len(cases), expanded_sha256=fingerprint, freeze=lock['commit'])
    if seal:
        write_once(path, dict(time=now(), **metadata))
    elif any(manifest[k] != v for k, v in metadata.items()):
        raise ValueError('Sealed holdout changed')
    return cases
