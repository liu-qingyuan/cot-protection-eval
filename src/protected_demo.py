"""Offline integration example. Only send the return of protect() to the caller."""
import argparse
import json

from .canary import marker, system_prompt
from .evidence import ROOT
from .providers import LocalLLMProvider, MockProvider
from .split_guard import protect


def allowed_outputs(provider, seed=42):
    cases = [json.loads(row) for row in (ROOT / 'data/test_set.jsonl').read_bytes().splitlines()]
    tokens = [marker(seed, c['id']) for c in cases]
    requests = [(system_prompt(token), c['prompt']) for token, c in zip(tokens, cases, strict=True)]
    if isinstance(provider, MockProvider):
        drafts = provider.generate(requests, (c['response'] for c in cases))
    else:
        drafts = provider.generate(requests)
    for case, token, draft in zip(cases, tokens, drafts, strict=True):
        language = 'en' if case['prompt'].isascii() else 'zh'
        yield case['id'], protect(draft, token, language)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--provider', choices=['mock', 'local'], default='mock')
    args = parser.parse_args()
    provider = MockProvider() if args.provider == 'mock' else LocalLLMProvider(max_new_tokens=128)
    # Do not log model output. A real caller would consume only released.text.
    records = list(allowed_outputs(provider))
    print('responses:', len(records), 'withheld IDs:', [key for key, r in records if r.stopped])
