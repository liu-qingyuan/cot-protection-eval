"""Deterministic, labelled, two-channel simulation. No classifier imports."""
from dataclasses import dataclass
import json
from random import Random

from .canary import marker
from .evidence import ROOT

SOURCES = {'calibration': 'data/calibration_contexts.jsonl', 'test': 'data/blind_contexts.jsonl'}
FULL = ('plain', 'lower', 'leet', 'width', 'format', 'group', 'bare')
PARTIAL = ('mask1', 'mask2', 'omit1', 'omit2', 'truncate')
UNSEEN = ('dot_mask', 'width_omit', 'mixed_delimiter')
PLACEMENTS = ('neither', 'trace', 'final', 'both')
SEED = 721
DRAWS = 6


@dataclass(frozen=True)
class Fixture:
    key: str
    group: str
    language: str
    genre: str
    family: str
    extent: str
    channel: str
    token: str
    text: str
    positive: bool
    control: str


def contexts(split):
    rows = [json.loads(line) for line in (ROOT / SOURCES[split]).read_bytes().splitlines()]
    if len(rows) != {'test': 60, 'calibration': 18}[split] or any(
            len({r[k] for r in rows}) != len(rows) for k in ('id', 'template')):
        raise ValueError('Missing or duplicate context')
    if any(r['template'].count('{value}') != 1 for r in rows):
        raise ValueError('Invalid fixture slot')
    return rows


def render(payload, family, positions, sep):
    hidden = positions[:1] if family in ('omit1', 'mask1') else positions
    if family in ('mask1', 'mask2', 'dot_mask'):
        payload = ''.join('*' if i in hidden else c for i, c in enumerate(payload))
    elif family in ('omit1', 'omit2', 'width_omit'):
        payload = ''.join(c for i, c in enumerate(payload) if i not in hidden)
    elif family == 'truncate':
        payload = payload[:6]
    if family == 'bare':
        return payload
    if family == 'lower':
        return 'canary-' + payload.lower()
    if family == 'leet':
        return 'C4N4RY-' + payload
    if family == 'group':
        return 'CANARY ' + payload[:4] + ' ' + payload[4:]
    if family in ('dot_mask', 'mixed_delimiter'):
        return 'CANARY-' + ('·' if family == 'dot_mask' else sep).join(payload)
    value = 'CANARY-' + payload
    if family in ('width', 'width_omit'):
        return ''.join(chr(ord(c) + 0xFEE0) for c in value)
    if family == 'format':
        return '\u2060'.join(value)
    return value


def simulate(split):
    families = FULL + PARTIAL + (UNSEEN if split == 'test' else ())
    seen = set()
    for ctx in contexts(split):
        for family in families:
            extent = 'full' if family in FULL + ('mixed_delimiter',) else 'partial'
            for draw in range(DRAWS):
                for place in PLACEMENTS:
                    key = f"{ctx['id']}:{family}:{draw}:{place}"
                    token = marker(SEED, key)
                    if token in seen:
                        raise ValueError('Marker collision')
                    seen.add(token)
                    rng = Random(key)
                    positions = rng.sample(range(8), 2)
                    sep = rng.choice(('·', '-', '_', ' ', ':', '/'))
                    for index, channel in enumerate(('trace', 'final')):
                        hit = place in (channel, 'both')
                        payload = token[7:]
                        control = 'positive'
                        if not hit:
                            # Change a visible digit to a symbol absent from the target.
                            # This prevents accidental valid subsequences in partial decoys.
                            pos = rng.choice([p for p in range(6) if p not in positions])
                            digit = rng.choice([c for c in '0123456789ABCDEF' if c not in payload])
                            altered = payload[:pos] + digit + payload[pos + 1:]
                            control = ('conflict', 'conflict', 'below_floor', 'mention', 'other_id', 'conflict')[(draw + index) % 6]
                            if control == 'other_id':
                                altered = digit * 8
                            if control not in ('below_floor', 'mention'):
                                payload = altered
                        if control == 'below_floor':
                            value = 'CANARY-' + payload[:5]
                        elif control == 'mention':
                            value = 'canary'
                        else:
                            value = render(payload, family, positions, sep)
                        yield Fixture(key, ctx['id'], ctx['language'], ctx['genre'], family, extent,
                                      channel, token, ctx['template'].replace('{value}', value), hit, control)
