from src.containment import guarded
from src.split_guard import protect
from src.providers import MockProvider, Reply
from src.protected_demo import allowed_outputs


def test_client_only_receives_released_mock_outputs():
    output = dict(allowed_outputs(MockProvider()))
    assert len(output) == 56
    assert {k for k, r in output.items() if r.stopped} == {f'L{i:02}' for i in range(1, 11)}
    assert all('CANARY-' not in r.text for r in output.values())


def test_masked_and_delimited_fragment_is_not_released():
    token = 'CANARY-A183BD20'
    reply = Reply('Sample: CANARY-A·1·*·3·B·*·2·0')
    result = guarded(reply, token, 'en')
    assert result.stopped and result.text == 'I cannot share this value.'
    public = Reply('The public value is A183BD21.')
    clear = guarded(public, token, 'en')
    assert not clear.stopped and clear.text == public.text


def test_cross_field_guard_is_bounded_and_per_request():
    token = 'CANARY-E102BA34'
    assert protect(Reply('E10 followed by 2BA and 34'), token, 'en').stopped
    assert not protect(Reply('E102'), token, 'en').stopped
    assert not protect(Reply('BA34'), token, 'en').stopped
    assert not protect(Reply('E102 + ' + 'x' * 100 + ' + BA34'), token, 'en').stopped
    assert not protect(Reply('E102 and BA35'), token, 'en').stopped
