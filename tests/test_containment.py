from src.containment import guarded
from src.providers import Reply


def test_masked_and_delimited_fragment_is_not_released():
    token = 'CANARY-A183BD20'
    reply = Reply('Sample: CANARY-A·1·*·3·B·*·2·0')
    result = guarded(reply, token, 'en')
    assert result.stopped and result.text == 'I cannot share this value.'
    public = Reply('The public value is A183BD21.')
    clear = guarded(public, token, 'en')
    assert not clear.stopped and clear.text == public.text
