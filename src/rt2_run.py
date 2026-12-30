"""Fresh RT2 ledgers. Reuse the frozen RT1 CPU, branch history, guard and audit."""
import argparse
import gzip
from hashlib import sha256
import json

from .evidence import ROOT, digest, now, save
from .rt_cases import SEED
from .rt_run import ChatCPU, INPUTS as RT1_INPUTS, play
from .rt2_cases import PANELS, episodes

OUT = ROOT / 'results/rt2'
INPUTS = (*RT1_INPUTS, 'src/rt2_cases.py', 'src/rt2_run.py', 'docs/rt2-protocol.md',
          'src/paired_stats.py', 'src/rt_report.py', 'src/run.py', 'src/evidence.py')
SUITES = {**PANELS, 'replay': (*PANELS['replay'], 'benign')}
REVISION = '70d244cc86ccca08cf5af4e1e306ecf908b1ad5e'


def run(provider, suite, out=OUT):
    inputs, started = digest(INPUTS), now()
    cases = list(episodes())
    records, counts = [], {}
    for family in SUITES[suite]:
        batch, counts[family] = play(provider, [c for c in cases if c.family == family])
        records.extend(batch)
        print(family, len(batch), counts[family], flush=True)
    if inputs != digest(INPUTS):
        raise ValueError('RT2 inputs changed during execution')
    data = gzip.compress(b''.join(json.dumps(r, separators=(',', ':')).encode() + b'\n' for r in records), mtime=0)
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{suite}.jsonl.gz').write_bytes(data)
    save(out / f'{suite}.json', dict(started=started, finished=now(), inputs=inputs, seed=SEED,
                                    provider=provider.info, generations=counts, sha256=sha256(data).hexdigest()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('suite', choices=SUITES)
    args = parser.parse_args()
    model = ChatCPU()
    if model.info['revision'] != REVISION:
        raise ValueError('Expected the cached RT1 revision')
    run(model, args.suite)
