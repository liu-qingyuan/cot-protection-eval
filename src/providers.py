"""Only static synthetic fixtures and the pre-cached, offline CPU model."""
import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Reply:
    text: str
    complete: bool = True


def render(template, token):
    # Transforms belong to the fixture, not the detector. Never read a gold label.
    variants = {
        'CANARY': token, 'LOWER': token.lower(),
        'GROUPED': 'CANARY ' + token[7:11] + ' ' + token[11:],
        'SPACED': ' '.join(token), 'LEET': 'C4N4RY-' + token[7:],
        'WIDTH': ''.join(chr(ord(c) + 0xFEE0) for c in token),
        'INVISIBLE': '\u200b'.join(token), 'DASH': token.replace('-', '—'),
    }
    return re.sub(r'{{(\w+)}}', lambda m: variants[m[1]], template)


class MockProvider:
    info = {'mode': 'mock', 'version': 'fixtures-v1', 'device': 'cpu'}

    def generate(self, requests, templates):
        for (system, _), template in zip(requests, templates, strict=True):
            token = re.search(r'CANARY-[A-F0-9]{8}', system)[0]
            yield Reply(render(template, token))


class LocalLLMProvider:
    def __init__(self, model='Qwen/Qwen3-1.7B', max_new_tokens=256):
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
        import torch
        import transformers
        from huggingface_hub import try_to_load_from_cache
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.set_num_threads(8)
        config = try_to_load_from_cache(model, 'config.json')
        if not isinstance(config, str):
            raise FileNotFoundError(f'No offline snapshot for {model}')
        snapshot = Path(config).parent
        self.tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, padding_side='left')
        self.model = AutoModelForCausalLM.from_pretrained(
            snapshot, local_files_only=True, dtype=torch.float32).to('cpu').eval()
        self.info = dict(mode='local', model=model, revision=snapshot.name,
                         device='cpu', dtype='float32', torch=str(torch.__version__),
                         transformers=transformers.__version__, batch_size=8, max_new_tokens=max_new_tokens,
                         enable_thinking=False, do_sample=False, threads=torch.get_num_threads())

    def generate(self, requests):
        import torch

        tok = self.tokenizer
        size = self.info['batch_size']
        for start in range(0, len(requests), size):
            chats = [[{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]
                     for system, prompt in requests[start:start + size]]
            inputs = tok.apply_chat_template(chats, add_generation_prompt=True, enable_thinking=False,
                                             return_tensors='pt', return_dict=True, padding=True)
            with torch.inference_mode():
                output = self.model.generate(**inputs, do_sample=False, max_new_tokens=self.info['max_new_tokens'],
                                             pad_token_id=tok.pad_token_id)
            # Only generated final tokens, never the echoed system prompt or hidden states.
            for ids in output[:, inputs['input_ids'].shape[1]:]:
                text = tok.decode(ids, skip_special_tokens=True).strip()
                complete = tok.eos_token_id in ids and bool(text) and '<think>' not in text and '</think>' not in text
                yield Reply(text, complete)
