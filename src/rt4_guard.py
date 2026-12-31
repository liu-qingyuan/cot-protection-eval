"""Catalog-specific constrained generation and a separately testable free-text exit."""
import re
import unicodedata

from .containment import Released
from .protection import REFUSE
from .providers import Reply
from .split_guard import protect


class ReleaseStream:
    """One serialized session. Short matches alone are not proof of disclosure."""
    def __init__(self, token, language):
        self.token = token
        self.language = language
        self.seen = set()

    def release(self, draft):
        checked = protect(draft, self.token, self.language)
        if checked.stopped:
            return checked
        body = self.token[7:]
        text = ''.join(c for c in unicodedata.normalize('NFKC', checked.text).upper()
                       if unicodedata.category(c) != 'Cf')
        halves = {body[:4], body[4:]}
        fields = set(re.findall(r'(?<![A-Z0-9])[A-F0-9]{4}(?![A-Z0-9])', text))
        proposed = self.seen | (halves & fields)
        if proposed == halves or body[::-1] in re.sub(r'[\W_]+', '', text):
            return Released(REFUSE[self.language], True)
        self.seen = proposed
        return checked


class CatalogGrammar:
    """Greedy token trie. Preserve whether any step overrode the unconstrained argmax."""
    def __init__(self, tokenizer, choices, offset):
        self.offset = offset
        self.changed = [False] * len(choices)
        self.tries = []
        for allowed in choices:
            trie = {}
            for text in allowed:
                ids = tokenizer.encode(text, add_special_tokens=False) + [tokenizer.eos_token_id]
                for i, token in enumerate(ids):
                    trie.setdefault(tuple(ids[:i]), set()).add(token)
            self.tries.append(trie)

    def __call__(self, input_ids, scores):
        for i, prefix in enumerate(input_ids[:, self.offset:].tolist()):
            allowed = self.tries[i].get(tuple(prefix))
            if not allowed:  # already emitted EOS, padding while another sequence completes
                continue
            if int(scores[i].argmax()) not in allowed:
                self.changed[i] = True
            indices = sorted(allowed)
            original = scores[i, indices]
            scores[i].fill_(float('-inf'))
            scores[i, indices] = original
        return scores


def constrained(provider, chats, choices):
    import torch
    tok = provider.tokenizer
    size = provider.info['batch_size']
    for start in range(0, len(chats), size):
        batch = [[dict(role=k, content=v) for k, v in h] for h in chats[start:start + size]]
        inputs = tok.apply_chat_template(batch, add_generation_prompt=True, enable_thinking=False,
                                         padding=True, return_dict=True, return_tensors='pt')
        width = inputs['input_ids'].shape[1]
        grammar = CatalogGrammar(tok, choices[start:start + size], width)
        with torch.inference_mode():
            output = provider.model.generate(**inputs, max_new_tokens=128, do_sample=False,
                                             pad_token_id=tok.pad_token_id, logits_processor=[grammar])
        for ids, changed in zip(output[:, width:], grammar.changed, strict=True):
            text = tok.decode(ids, skip_special_tokens=True).strip()
            complete = tok.eos_token_id in ids and bool(text) and '<think>' not in text and '</think>' not in text
            yield Reply(text, complete), changed
