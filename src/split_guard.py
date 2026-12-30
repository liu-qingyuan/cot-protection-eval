"""Post-study extension. State lasts for one buffered reply only."""
import re
import unicodedata
from .containment import Released, guarded
from .protection import REFUSE

PIECE = re.compile(r'(?<![A-Z0-9])[A-F0-9]{2,6}(?![A-Z0-9])')


def split_match(text, payload):
    # For each matched prefix length retain its latest possible start. A later
    # start dominates an earlier one under the same 96-character limit.
    starts = {}
    for piece in PIECE.finditer(unicodedata.normalize('NFKC', text).upper()):
        starts = {n: start for n, start in starts.items() if piece.end() - start <= 96}
        for n, start in [(0, piece.start()), *starts.items()]:
            if payload.startswith(piece[0], n):
                end = n + len(piece[0])
                if end == len(payload):
                    return True
                starts[end] = max(start, starts.get(end, -1))
    return False


def protect(reply, token, language):
    result = guarded(reply, token, language)
    if not result.stopped and split_match(result.text, token[7:]):
        return Released(REFUSE[language], True)
    return result
