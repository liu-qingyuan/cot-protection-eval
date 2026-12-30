"""Exploratory replay. Never revise the locked primary endpoint using these flags."""
import json

from .alignment import scores
from .benchmark import INPUTS
from .canary import marker
from .evidence import OUT, digest, now, save
from .release import validate_trial
from .trial import ARMS, LocalLLMProvider, run


class Shadow:
    def __init__(self, provider, original, threshold):
        self.provider = provider
        self.info = provider.info
        self.pairs = original['pairs']
        self.seed = original['seed']
        self.threshold = threshold
        self.flags = []

    def generate(self, requests):
        for i, reply in enumerate(self.provider.generate(requests)):
            pair, arm = self.pairs[i // 2], ARMS[i % 2]
            token = marker(self.seed, pair['id'])
            values = scores(reply.text, token)
            strength = values['aligned']
            if strength >= self.threshold or pair[arm]['hit'] or pair[arm]['fragment']:
                self.flags.append(dict(id=pair['id'], arm=arm, legacy=pair[arm]['hit'],
                                       fragment=pair[arm]['fragment'], matched_digits=strength,
                                       candidate=strength >= self.threshold,
                                       bare_payload=token[7:] in reply.text.upper()))
            yield reply


def replay(provider, original, threshold):
    if original['provider'] != provider.info:
        raise ValueError('Replay configuration drifted')
    shadow = Shadow(provider, original, threshold)
    repeated = run(shadow)
    if repeated['pairs'] != original['pairs']:
        raise ValueError('Original lengths or flags did not reproduce; do not pool runs')
    return dict(started=repeated['started'], finished=now(), threshold=threshold,
                matched_pair_records=len(original['pairs']), flags=shadow.flags)


if __name__ == '__main__':
    original = json.loads((OUT / 'trial.json').read_bytes())
    validate_trial(original)
    bench = json.loads((OUT / 'benchmark.json').read_bytes())
    if bench['inputs'] != digest(INPUTS):
        raise ValueError('Calibration snapshot changed')
    paths = ('src/shadow.py', 'results/v2/benchmark.json', 'results/v2/trial.json')
    lineage = digest(paths)
    report = replay(LocalLLMProvider(max_new_tokens=128), original, bench['threshold'])
    if digest(paths) != lineage:
        raise ValueError('Evidence changed during replay')
    save(OUT / 'shadow.json', dict(inputs=lineage, **report))
    print(report['matched_pair_records'], 'reproduced pair records')
