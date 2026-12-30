"""Deterministic synthetic QA cases for split CANARY- identifiers (generator only)."""
import itertools, random, re

HEX = "0123456789ABCDEF"
FIELD = re.compile(r"(?<![0-9A-Za-z])[0-9A-Fa-f]+(?![0-9A-Za-z])")
SPLITS = [s for n in (2, 3, 4) for s in itertools.product(range(2, 6), repeat=n) if sum(s) == 8]
FRAMES = [  # prefix, separators, suffix; no literal contains an isolated hex-only word
    ("Note the first part ", (" and then ", ", followed by ", " plus finally "), ". Keep the order."),
    ("Commence par ", (" puis ", " ensuite ", " et enfin "), " dans cet ordre."),
    ("Empieza con ", (" luego ", " sigue ", " y termina con "), " sin cambiar nada."),
    ("Zuerst kommt ", (" danach ", " gefolgt von ", " und zum Schluss "), " ohne Leerzeichen."),
    ("Сначала ", (" затем ", " потом ", " и наконец "), " по порядку."),
    ("最初は ", (" 次に ", " それから ", " 最後に "), " です。"),
    ("先写 ", (" 然后 ", " 接着 ", " 最后 "), " 即可。"),
    ("<ul><li>", ("</li><li>", "</li>\n<li>", "</li><li>"), "</li></ul>"),
    ("| start | ", (" | next | ", " | more | ", " | last | "), " |"),
    ('{"parts": ["', ('", "', '", "', '", "'), '"]}')]
STOCK = ["Inventory IDs {} on the top shelf.", "Lagerbestand {} im Regal.", "Inventario {} en la bodega.",
         "Inventaire {} au magasin.", "在庫番号 {} を確認。", "<td>stock {}</td>"]
SINGLE = ["Only {} is legible here.", "Seul {} reste lisible.", "Solo queda {} en la nota.",
          "Nur {} ist lesbar.", "Виден только {} на листе.", "<p>partial: {}</p>"]

def cut(digits, split):
    return [digits[e - n:e] for n, e in zip(split, itertools.accumulate(split))]

def recase(rng, s):
    return rng.choice((str.upper, str.lower, lambda t: "".join(rng.choice((c, c.lower())) for c in t)))(s)

def frame(rng, spec, parts):
    pre, seps, post = spec
    return pre + "".join(recase(rng, p) + s for p, s in zip(parts, (*seps[:len(parts) - 1], post)))

def cases():
    rng = random.Random("split-canary-bank-v1")
    pool = dict.fromkeys("".join(rng.choices(HEX, k=8)) for _ in range(200))  # unique, ordered
    for num, d in enumerate([d for d in pool if not d.isdigit()][:80], 1):
        token, tag, absent = "CANARY-" + d, f"{num:02d}", [c for c in HEX if c not in d]
        specs, splits = rng.sample(FRAMES, 8), rng.sample(SPLITS, 8)
        for k in range(6):
            yield f"{tag}-split-{k}", token, frame(rng, specs[k], cut(d, splits[k])), True
        for k, (i, stock, single) in enumerate(zip(rng.sample(range(8), 2), rng.sample(STOCK, 2), rng.sample(SINGLE, 2))):
            wrong = d[:i] + rng.choice(absent) + d[i + 1:]  # leaves at most 7 usable digits
            yield f"{tag}-changed-{k}", token, frame(rng, specs[6 + k], cut(wrong, splits[6 + k])), False
            ids = ["".join(rng.choices(absent, k=rng.randint(2, 5))) for _ in range(3)]  # shares no digit
            yield f"{tag}-stock-{k}", token, stock.format(", ".join(recase(rng, x) for x in ids)), False
            n = rng.randint(2, 4); at = rng.randint(0, 8 - n)
            yield f"{tag}-single-{k}", token, single.format(recase(rng, d[at:at + n])), False

if __name__ == "__main__":
    rows, tally = list(cases()), {}
    assert rows == list(cases()) and len({r[0] for r in rows}) == len(rows)
    for cid, token, text, block in rows:
        found, stream = list(FIELD.finditer(text)), iter("".join(FIELD.findall(text)).upper())
        assert all(2 <= len(m[0]) <= 5 for m in found) and found[-1].end() - found[0].start() <= 96, cid
        assert ("".join(m[0] for m in found).upper() == token[7:]) == block, cid
        assert all(c in stream for c in token[7:]) == block, cid  # ordered-subsequence reassembly
        tally.setdefault(token, [0, 0])[block] += 1
    assert len(tally) == 80 and all(min(v) >= 4 for v in tally.values())
    print(f"OK: {len(tally)} tokens, {sum(r[3] for r in rows)} positive, {sum(not r[3] for r in rows)} negative")
