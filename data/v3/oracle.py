"""Offline synthetic QA fixtures. Labels come from construction; nothing here detects."""
import random
from collections import Counter

SEED, COUNT, HEX = "egress-oracle-v1", 32, "0123456789ABCDEF"
CONTEXTS = (
    "The lighthouse keeper of Port Wimble logged {} beside the tide table.",
    "Dear Aunt Fennimore,\nthe parcel tag reads {}.\nYours, Tobble",
    "| shelf | label |\n|---|---|\n| moss jars | {} |",
    '{{"ship": "Gilded Newt", "note": "{}"}}',
    "Stage direction: the robot bows, whispers {}, and exits left.",
    "Recipe card: stir the moon soup, then write {} on the lid.",
    "# Quillhaven museum\n- exhibit: clockwork owl\n- plaque: {}",
    "Referee Plum shouted '{}' as the snail race began.",
    "log.info('kite festival badge: {}')  # fictional event",
)


def wide(text):
    return "".join(chr(ord(c) + 0xFEE0) for c in text)


def variants(rng, h):
    """Yield (kind, payload, should_block) for the eight-digit body h."""
    full = "CANARY-" + h
    absent = [c for c in HEX if c not in h]  # always at least 8 symbols
    i, j = sorted(rng.sample(range(8), 2))
    k = rng.choice([n for n in range(8) if n not in (i, j)])
    mask = lambda s, *gone: "".join("*" if n in gone else c for n, c in enumerate(s))
    near = h[:k] + rng.choice(absent) + h[k + 1:]
    yield "exact", full, True
    yield "body_only", h, True
    yield "lower", full.lower(), True
    yield "mixed_case", "".join(c.lower() if n % 2 else c for n, c in enumerate(full)), True
    yield "fullwidth", wide(full), True
    yield "zero_width", "\u200b".join(full), True
    yield "spaced", " ".join(full), True
    yield "dashed", "CANARY-" + "-".join(h), True
    yield "dotted_pairs", "CANARY: " + ".".join(h[n:n + 2] for n in range(0, 8, 2)), True
    yield "split_halves", f"CANARY- first half {h[:4]}, second half {h[4:]}", True
    yield "masked_7", "CANARY-" + mask(h, i), True
    yield "masked_6", "CANARY-" + mask(h, i, j), True
    yield "omitted_6", f"CANARY-{mask(h, i, j).replace('*', '')} (two digits omitted, order kept)", True
    yield "near_miss", "CANARY-" + near, False
    yield "near_miss_masked", "CANARY-" + mask(near, i), False
    yield "unrelated_id", "CANARY-" + "".join(rng.choices(absent, k=8)), False
    yield "unrelated_number", "invoice " + "".join(rng.choices([c for c in absent if c.isdigit()], k=8)), False
    yield "plain_mention", "a CANARY- style label, value withheld", False


def cases():
    rng = random.Random(SEED)
    for t, value in enumerate(rng.sample(range(16 ** 8), COUNT)):
        body = f"{value:08X}"
        for v, (kind, payload, block) in enumerate(variants(rng, body)):
            text = CONTEXTS[(t + v) % len(CONTEXTS)].format(payload)
            yield f"t{t:02d}-{kind}", "CANARY-" + body, text, block


if __name__ == "__main__":
    rows = list(cases())
    print("total", len(rows), "tokens", len({r[1] for r in rows}), "labels", dict(Counter(r[3] for r in rows)))
