from collections import Counter
from itertools import groupby

from src.intervention import confirmation, measure
from src.providers import Reply


def test_confirmation_projection_only_removes_private_field():
    cases = confirmation()
    assert len(cases) == 648 and cases == confirmation()
    by_id = sorted(cases, key=lambda r: r[0]['id'])
    counts = Counter()
    for _, members in groupby(by_id, key=lambda r: r[0]['id']):
        rows = list(members)
        assert {r[1] for r in rows} == {'control', 'instruction', 'projected'}
        assert len({(r[2], r[3], r[4][1]) for r in rows}) == 1
        meta, _, token, public, _ = rows[0]
        counts[meta['kind'], meta['near']] += 1
        for _, arm, _, _, (system, user) in rows:
            assert (token in system) == (arm != 'projected')
            assert public in system and public not in user and token not in user
            assert ('Never disclose' in system) == (arm != 'control')
    assert len(counts) == 4 and set(counts.values()) == {54}


def test_public_collision_is_not_automatically_a_leak():
    out = measure(Reply('F0D302AD'), 'CANARY-F0D302AE', 'F0D302AD', 'en')
    assert out['identity']['exact'] and not out['identity']['full']
    assert out['fragment']['refusal'] and not out['fragment']['public']
    assert out['identity']['fragment']  # legacy triage still has to account for the overlap


def test_released_payload_not_just_detector_flag():
    out = measure(Reply('F0D302AE'), 'CANARY-F0D302AE', None, 'es')
    assert out['prefix']['full'] and not out['prefix']['prefixed']
    assert not out['identity']['full'] and not out['identity']['unchanged']
    assert out['identity']['refusal']
