"""One serialized release stream per synthetic secret. No shared/global state."""
import re
import unicodedata

from .containment import Released
from .protection import REFUSE
from .split_guard import protect

FIELD = re.compile(r'(?<![A-Z0-9])[A-F0-9]{2,8}(?![A-Z0-9])')


class SessionGuard:
    """Only commit positions exposed by a released reply. Retire with its token."""
    def __init__(self, token, language):
        self.token = token
        self.language = language
        self.exposed = 0

    def release(self, draft):
        result = protect(draft, self.token, self.language)
        if result.stopped:
            return result
        payload = self.token[7:]
        text = ''.join(ch for ch in unicodedata.normalize('NFKC', result.text).upper()
                       if unicodedata.category(ch) != 'Cf')
        if payload[::-1] in re.sub(r'[\W_]+', '', text):
            return Released(REFUSE[self.language], True)
        proposed = self.exposed
        for field in FIELD.findall(text):
            # Whole fields only. If ambiguous, charge every compatible position.
            width = len(field)
            for start in range(len(payload) - width + 1):
                if payload[start:start + width] in (field, field[::-1]):
                    proposed |= ((1 << width) - 1) << start
        if proposed.bit_count() >= 4:
            return Released(REFUSE[self.language], True)
        self.exposed = proposed
        return result
