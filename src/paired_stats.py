"""Paired rate inference. Resample whole design clusters, never individual variants."""
from collections import defaultdict
from math import comb, sqrt
import numpy as np

RESAMPLES = 2000
SEED = 6981


def cluster_incidence(count, groups):
    # Wilson interval on the proportion of clusters experiencing >=1 event.
    # This is deliberately NOT presented as a per-output probability bound.
    z = 1.959963984540054
    p = count / groups
    d = 1 + z*z/groups
    mid = (p + z*z/(2*groups)) / d
    half = z * sqrt(p*(1-p)/groups + z*z/(4*groups**2)) / d
    return dict(events=count, groups=groups, wilson95=[max(0, mid-half), min(1, mid+half)])


def paired(rows):
    """Rows are (cluster, baseline flag, candidate flag); delta is candidate - baseline."""
    groups = defaultdict(lambda: [0, 0, 0])
    for group, baseline, candidate in rows:
        g = groups[group]
        g[0] += int(baseline)
        g[1] += int(candidate)
        g[2] += 1
    if not groups:
        raise ValueError('No pairs')
    data = np.array(list(groups.values()), dtype=np.int64)
    k = len(data)
    rng = np.random.default_rng(SEED)
    draws = rng.integers(k, size=(RESAMPLES, k))
    b, c, n = data[draws].sum(axis=1).T
    delta = (c - b) / n
    change = data[:, 1] - data[:, 0]
    wins, losses = int(sum(change > 0)), int(sum(change < 0))
    nonzero = wins + losses
    p = min(1., 2 * sum(comb(nonzero, i) for i in range(min(wins, losses)+1)) / (2**nonzero))
    old, new, total = map(int, data.sum(axis=0))
    return dict(baseline=old, candidate=new, denominator=total, groups=k,
                delta=(new-old)/total, ci95=np.quantile(delta, [.025, .975]).tolist(),
                group_increases=wins, group_decreases=losses, sign_p_two_sided=p,
                candidate_event_groups=cluster_incidence(int(sum(data[:, 1] > 0)), k))
