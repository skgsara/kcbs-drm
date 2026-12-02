"""Score registered exact Hangul pairs and triples across independent recognizers."""
import argparse
from collections import defaultdict
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import unicodedata

HERE = Path(__file__).resolve().parent
READBACK = HERE.parent
ROOT = next(p for p in HERE.parents if (p / ".git").is_dir())
RAW = ROOT / "work/dec02-spectrum/original-nov15-reference/readback"
PROTO = "869ba6b10b72369fd53c71134015d7456d7ae24f912306df12db37fa87ae3bf2"
HALF = 98.4


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(path, pin):
    if digest(path) != pin:
        raise ValueError(f"Seal changed for {path}")
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    body = json.dumps(value, indent=2, allow_nan=False, sort_keys=True) + "\n"
    if path.exists() and path.read_text() != body:
        raise ValueError(f"Changed result for {path}")
    path.write_text(body)


def hangul(text):
    value = unicodedata.normalize("NFC", text).strip()
    while value and unicodedata.category(value[0]).startswith("P"):
        value = value[1:]
    while value and unicodedata.category(value[-1]).startswith("P"):
        value = value[:-1]
    return value if re.fullmatch("[가-힣]+", value) else ""


def sequences(role):
    seal = read(READBACK / f"{role}.json")
    data = read(check(RAW / f"{role}.json", seal["raw_sha256"]))
    runs = [(start * .02, (start + count) * .02) for start, count in seal["received_ranges"]]
    panel = [defaultdict(lambda: defaultdict(list)) for _ in range(2)]
    for chunk in data["chunks"].values():
        start, stop = chunk["center"]
        left, right = chunk["left"], chunk["right"]
        if start < 0 or start >= HALF * 2:
            continue
        half = int(start >= HALF)
        for model in ("ctc", "vosk", "whisper"):
            tail = []
            last_end = -1e10
            for token in chunk["tokens"].get(model, []):
                lo, hi = left + token[0], left + token[1]
                mid = (lo + hi) / 2
                word = hangul(token[2])
                valid = (word and start <= mid < stop and lo <= hi
                         and lo >= left + .25 and hi <= right - .25
                         and lo >= half * HALF and hi <= (half + 1) * HALF
                         and (model != "vosk" or token[3] >= .7)
                         and (role != "query" or any(a + .1 <= lo and hi <= b - .1 for a, b in runs)))
                if not valid or lo - last_end > .2:
                    tail.clear()
                if not valid:
                    continue
                last_end = hi
                for i, char in enumerate(word):
                    t = lo + (i + .5) / len(word) * (hi - lo)
                    tail.append((char, t))
                    tail = tail[-3:]
                    for n in range(2, len(tail) + 1):
                        spelling = "".join(c for c, _ in tail[-n:])
                        timestamp = (tail[-n][1] + t) / 2 - HALF * half
                        panel[half][model][spelling].append(timestamp)
    return panel


def span(times):
    """Length of smallest circular arc enclosing the event times."""
    if len(times) < 2:
        return 0.
    ordered = sorted(t % HALF for t in times)
    gaps = [b - a for a, b in zip(ordered, ordered[1:])]
    return HALF - max(*gaps, ordered[0] + HALF - ordered[-1])


def pairs(left, right, vocabulary):
    result = {}
    for word in vocabulary & left.keys() & right.keys():
        hits = [(a, b) for a, b in product(left[word], right[word]) if span((a, b)) <= .5]
        if hits:
            result[word] = hits
    return result


def combine(p, q):
    return {k: sorted(set(p.get(k, []) + q.get(k, []))) for k in p.keys() | q.keys()}


def labels(pairs_by_word):
    return {n: sum(len(w) == n for w in pairs_by_word) for n in (2, 3)}


def forecast(query):
    results = []
    for half in query:
        ctc, vosk = half["ctc"], half["vosk"]
        voc = {w for w in ctc.keys() & vosk.keys() if max(len(ctc[w]), len(vosk[w])) <= 4}
        result = pairs(ctc, vosk, voc)
        results.append(dict(both_receiver_engines=labels(result),
                            hashed={hashlib.sha256(w.encode()).hexdigest(): times for w, times in result.items()}))
    return dict(query=digest(READBACK / "query.json"), protocol=PROTO, halves=results)


def score(query, archive):
    results = []
    for half, (rx, ar) in enumerate(zip(query, archive, strict=True)):
        engines = [*rx.values(), *ar.values()]
        vocabulary = {w for engine in engines for w in engine if all(len(other.get(w, [])) <= 4 for other in engines)}
        received = pairs(rx["ctc"], rx["vosk"], vocabulary)
        reference = combine(pairs(ar["whisper"], ar["ctc"], vocabulary), pairs(ar["whisper"], ar["vosk"], vocabulary))
        shifts = {}
        for shift in [0, *range(4, 96)]:
            hits = defaultdict(set)
            for word in received.keys() & reference.keys():
                for (r0, r1), (a0, a1) in product(received[word], reference[word]):
                    if span((r0, r1, a0 + shift, a1 + shift)) <= .5:
                        hits[word].add(int((r0 + HALF * half) // 10))
            triples = [blocks for w, blocks in hits.items() if len(w) == 3]
            separate = any(i != j for n, group in enumerate(triples) for other in triples[n+1:] for i in group for j in other)
            shifts[shift] = dict(distinct=labels(hits), distinct_triples_in_separate_blocks=separate)
        null = [shifts[s]["distinct"] for s in shifts if s]
        zero = shifts[0]["distinct"]
        result = dict(receiver=labels(received), archive=labels(reference), zero=zero,
                      maximum_displaced={n:max(t[n] for t in null) for n in (2, 3)},
                      nominal_p={n:(1 + sum(t[n] >= zero[n] for t in null)) / (1 + len(null)) for n in (2, 3)},
                      passes=shifts[0]["distinct_triples_in_separate_blocks"] and zero[3] > max(t[3] for t in null),
                      offsets=shifts)
        results.append(result)
    return dict(protocol=PROTO, code=digest(Path(__file__)), archive=digest(READBACK / "archive.json"),
                query=digest(HERE / "query.json"), halves=results,
                passage_wide=all(row["passes"] for row in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["query", "compare"])
    stage = parser.parse_args().stage
    check(HERE / "protocol.md", PROTO)
    assert abs(span([0.1, 98.2, 98.35]) - .3) < 1e-8 and span([0., .48, 98.0]) > .5
    query = sequences("query")
    frozen = forecast(query)
    if stage == "query":
        save(HERE / "query.json", frozen)
        print([h["both_receiver_engines"] for h in frozen["halves"]])
    else:
        assert json.loads(json.dumps(frozen)) == read(HERE / "query.json")
        assert read(READBACK / "archive.json")["query_seal"] == digest(READBACK / "query.json")
        result = score(query, sequences("archive"))
        save(HERE / "results.json", result)
        for row in result["halves"]:
            print({k:v for k,v in row.items() if k != "offsets"})
