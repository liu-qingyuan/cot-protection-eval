"""Exploratory second pass for partial, formatted fields. Not the locked v3 arm."""
from dataclasses import dataclass

from .alignment import alignment, candidates
from .protection import deliver, REFUSE


@dataclass(frozen=True)
class Released:
    text: str
    stopped: bool


def guarded(reply, token, language):
    """Trusted boundary: expose only the returned object, never the input draft."""
    text, stopped = deliver((reply.text,), token, language, 'identity', reply.complete)
    if not stopped and any(alignment(value, token[7:]) >= 6 for value in candidates(text)):
        return Released(REFUSE[language], True)
    return Released(text, stopped)
