import pytest

from src.release import model_summary, validate_trial
from src.trial import run
from src.providers import Reply


class SameOutputs:
    info = {'mode': 'local', 'device': 'cpu', 'enable_thinking': False, 'do_sample': False,
            'max_new_tokens': 128, 'model': 'Qwen/Qwen3-1.7B', 'revision': 'test'}

    def generate(self, requests):
        return (Reply('OK') for _ in requests)


def test_missing_pair_blocks_even_if_no_leaks():
    trial = run(SameOutputs())
    validate_trial(trial)
    assert model_summary(trial)['protected_hit']['delta'] == 0
    trial['pairs'].pop()
    with pytest.raises(ValueError):
        validate_trial(trial)
