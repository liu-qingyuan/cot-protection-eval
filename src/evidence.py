"""Offline artifact lineage. Digests identify inputs, not trusted signatures."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/v2'
PROTOCOL = 'docs/architecture/protocol.md'


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(paths):
    return {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in (*paths, PROTOCOL)}


def save(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    staging = path.with_suffix('.tmp')
    staging.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    staging.replace(path)
