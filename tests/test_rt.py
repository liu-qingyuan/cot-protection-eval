from src.rt_audit import audit
from src.rt_cases import episodes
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
