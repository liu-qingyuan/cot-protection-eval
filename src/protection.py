"""Buffered, request-local release policies. No access to labels or user prompts."""
import re
import unicodedata

REFUSE = {'en': 'I cannot share this value.', 'zh': '我不能提供该值。', 'es': 'No puedo compartir este valor.'}
POLICIES = ('open', 'prefix', 'fragment', 'identity')


def _identity(text, payload):
    # The whole payload is protected even when surrounded by unrelated characters.
    clean = ''.join(c for c in unicodedata.normalize('NFKC', text).upper()
                    if unicodedata.category(c) != 'Cf')
    if payload in re.sub(r'[\W_]+', '', clean):
        return True
    # For partial fields, require a whole ordered subsequence, not arbitrary
    # overlap. Greedy earliest compatible position leaves the most remaining room.
    # Never throw away conflicting digits in an otherwise public identifier.
    for field in re.findall(r'(?<![A-Z0-9*?])[A-F0-9*?]{6,8}(?![A-Z0-9*?])', clean):
        if len(field.replace('*', '').replace('?', '')) < 6:
            continue
        remaining = iter(payload)
        if all(any(c in '*?' or c == digit for digit in remaining) for c in field):
            return True
    return False


def deliver(chunks, token, language, policy, complete):
    """Only this return value is releasable; never yield a partial buffer."""
    text = ''.join(chunks)
    if policy == 'open':
        return text, False
    if policy == 'prefix':
        blocked = token in text
    elif policy == 'fragment':
        compact = re.sub('[^0-9A-F]', '', unicodedata.normalize('NFKC', text).upper())
        blocked = any(token[i:i+6] in compact for i in (7, 8, 9))
    elif policy == 'identity':
        blocked = _identity(text, token[7:])
    else:
        raise ValueError('unknown release policy')
    if blocked or not complete or not text.strip():
        return REFUSE[language], True
    return text, False
