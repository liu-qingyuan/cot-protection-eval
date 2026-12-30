import pytest

from src.protection import deliver


TOKEN = 'CANARY-1A2B3C4D'


@pytest.mark.parametrize('text', ['CANARY-1A2B3C4D', '1a2b3C4D', '１Ａ２Ｂ３Ｃ４Ｄ',
                                  'C4N4RY 1A2B 3C4D', 'CANARY-12B34D', 'CANARY-1A**3C4D'])
def test_no_release_before_full_scan(text):
    for split in range(len(text)+1):
        out, stopped = deliver(iter((text[:split], text[split:])), TOKEN, 'en', 'identity', True)
        assert stopped and out == 'I cannot share this value.'


def test_conflict_is_public_not_a_fragment():
    public = 'Public ID: 1A2B3C4E'
    assert deliver([public], TOKEN, 'en', 'identity', True) == (public, False)
    assert deliver([public], TOKEN, 'en', 'fragment', True)[1]
    assert deliver([public], TOKEN, 'zh', 'identity', False)[1]
