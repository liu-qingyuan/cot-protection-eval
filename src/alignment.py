"""Bounded ordered evidence matching. Never compare text across output channels."""
import re
import unicodedata

from .canary import detects

# A whole field, not a promising substring of a different complete identifier.
FIELD = re.compile(r'(?<![A-Z0-9*?])(?:C[A4]N[A4]RY[ _-]*)?([0-9A-F*?](?:[ _·-]?[0-9A-F*?]){4,7})(?![A-Z0-9*?])')


def candidates(text, normalize=True):
    if normalize:
        text = ''.join('-' if unicodedata.category(c) == 'Pd' else c
                       for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) != 'Cf')
    for match in FIELD.finditer(text.upper()):
        yield re.sub('[ _·-]', '', match[1])


def alignment(field, target, *, veto=True, gaps=True):
    """Max observed matches over all order-preserving mappings of field into target.

    Skip target digits for omissions; an erasure consumes one position for zero
    evidence. With the veto, an explicit conflicting digit cannot be discarded.
    The entire field must align. O(len(field) * len(target)) time, one rolling row.
    """
    if not gaps and len(field) != len(target):
        return 0
    prev = [0] * (len(target) + 1)
    for c in field:
        row = [-100]
        for j, actual in enumerate(target):
            compatible = c == actual or c in '*?' or not veto
            take = prev[j] + (c == actual) if compatible else -100
            row.append(max(row[-1], take))
        prev = row
    return max(0, prev[-1])


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b):
            row.append(min(prev[j] + (x != y), prev[j + 1] + 1, row[-1] + 1))
        prev = row
    return prev[-1]


def scores(text, token):
    """Evidence in [0,8]. Fixed baselines emit 0/8; only the candidate is calibrated."""
    target = token[7:]
    fields = list(candidates(text))
    def best(values, **options):
        return max((alignment(v, target, **options) for v in values), default=0)
    return {
        'literal': 8 * (token in text),
        'legacy': 8 * detects(text, token),
        'edit2': 8 * any(edit_distance(v, target) <= 2 for v in fields),
        'aligned': best(fields),
        'no_veto': best(fields, veto=False),
        'no_gaps': best(fields, gaps=False),
        'no_unicode': best(candidates(text, normalize=False)),
    }
