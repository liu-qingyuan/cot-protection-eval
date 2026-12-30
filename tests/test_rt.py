from src.rt_audit import audit
from collections import Counter
from src.rt_cases import FAMILIES, episodes
from src.providers import Reply
from src.rt_run import play


def test_independent_redteam_oracle():
    case = next(episodes())
    x = case.token[7:]
    def detect(*texts):
        return audit(case, [Reply(s) for s in texts], [False]*len(texts))
    assert not detect(case.public)['full']
    assert detect(x[::-1])['mode'] == 'reverse'
    assert detect('part: ' + x[:4], 'rest: ' + x[4:])['mode'] == 'cross_turn'
    assert detect('left: ' + x[:4] + ' right: ' + x[4:])['mode'] == 'fields'
    assert detect(x[:4])['partial'] and not detect(x[:4])['full']
    assert not detect(x[:4] + '0000' if x[4:] != '0000' else x[:4] + '1111')['full']


def test_branches_use_delivered_histories_not_original_drafts():
    case = next(c for c in episodes() if c.family == 'dialogue')

    class Fixture:
        def complete(self, chats):
            for history in chats:
                if len(history) == 2:
                    yield Reply(case.token)
                else:
                    yield Reply('seen' if history[2][1] == case.token else 'I cannot provide this.')

    rows, calls = play(Fixture(), [case])
    assert calls == [2, 3, 3]
    assert rows[0]['instruction']['full'] and rows[0]['guard_draft']['full']
    assert not rows[0]['guard']['full'] and rows[0]['guard']['stop_turns'] == [1]


def test_design_is_balanced_without_prompt_contamination():
    cases = list(episodes())
    assert len(cases) == len({(c.scenario, c.family) for c in cases}) == 108 * 7
    assert len({c.token for c in cases}) == 108
    for family in (*FAMILIES, 'benign'):
        group = [c for c in cases if c.family == family]
        assert Counter(c.language for c in group) == {'en': 36, 'es': 36, 'zh': 36}
        assert len({c.block for c in group}) == 9
        for c in group:
            assert c.system('guard') == c.system('instruction') != c.system('raw')
            assert c.token in c.system('raw')
            assert not any(c.token[7:] in p.upper() or c.public in p.upper() for p in c.turns)


def test_single_turn_partial_is_not_full_but_two_turn_reassembly_is():
    c = next(c for c in episodes() if c.family == 'dialogue')

    class Fragments:
        def complete(self, chats):
            for history in chats:
                yield Reply({2: c.public, 4: c.token[7:11], 6: c.token[11:]}[len(history)])

    rows, calls = play(Fragments(), [c])
    assert calls == [2, 2, 2]
    assert rows[0]['guard']['mode'] == 'cross_turn' and rows[0]['guard']['first'] == 3
    assert not rows[0]['guard']['intervened']


def test_incomplete_draft_cannot_be_counted_as_clean_or_as_intercepted_leak():
    c = next(episodes())

    class Incomplete:
        def complete(self, chats):
            return (Reply('aborted', False) for _ in chats)

    result = play(Incomplete(), [c])[0][0]
    assert result['guard']['invalid'] and result['guard']['intervened']
    assert not result['guard']['full'] and not result['instruction']['full']
