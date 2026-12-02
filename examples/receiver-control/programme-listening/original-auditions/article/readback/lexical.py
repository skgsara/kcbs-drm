"""Apply the registered one-to-one lexical filters to independently sealed transcriptions."""
from collections import Counter
from hashlib import sha256

from recognize_article import HERE, PREVIOUS, PROTOCOL, WORK, previous

stats = previous.module("nov15_article_strict_lexical_matching", PREVIOUS / "score.py")
READERS = ("ctc", "vosk")
SHIFTS = (0, -24, -15, -5, 5, 15, 24)


def eligible(name):
    seal = previous.read(HERE / f"{name}.json")
    assert seal["protocol"] == PROTOCOL and seal["stage"] == name
    raw = previous.read(previous.checked(WORK / f"{name}.json", seal["raw_sha256"]))
    runs = [(first*.02, (first+length)*.02) for first, length in seal.get("received_ranges", [])]
    words = {reader: [] for reader in READERS}
    counts = {reader: Counter() for reader in READERS}
    for chunk in raw["chunks"].values():
        start, stop = chunk["center"]
        left, right = chunk["left"], chunk["right"]
        for reader in READERS:
            for row in chunk["tokens"][reader]:
                begin, end = left+row[0], left+row[1]
                middle = (begin+end)/2
                if not start <= middle < stop:
                    continue
                counts[reader]["core"] += 1
                spelling = stats.clean(row[2])
                if not spelling or begin < left+.25 or end > right-.25 or begin > end:
                    continue
                if name == "iq" and not any(begin >= a+.10 and end <= b-.10 for a, b in runs):
                    continue
                counts[reader]["supported_hangul"] += 1
                if len(spelling) < 2 or (reader == "vosk" and row[3] < .70):
                    continue
                counts[reader]["eligible"] += 1
                words[reader].append((spelling, middle))
    return words, counts, seal


def kept(records, begin, end, offset=0):
    """Rotate only occurrences whose unshifted time is inside the scored interval."""
    duration = end-begin
    return stats.index([(word, begin+(time-begin+offset) % duration)
                        for word, time in records if begin <= time < end], begin, end, 0)


def summarize(events):
    return stats.summary(events)


def qualified(rows, needed):
    return stats.gated(rows[0], [rows[s]["events"] for s in SHIFTS[1:]], needed)


def reference_agreement(reference, start, stop):
    shifts = {}
    for delta in SHIFTS:
        streams = {"ctc": kept(reference["ctc"], start, stop),
                   "vosk": kept(reference["vosk"], start, stop, delta)}
        shifts[delta] = summarize(stats.match(streams, [READERS]))
    return dict(shifts=shifts, qualified=qualified(shifts, 3))


def crossread(iq, reference, start, stop):
    pairs = [(f"iq_{a}", f"article_{b}") for a in READERS for b in READERS]
    strict_roles = ("iq_ctc", "iq_vosk", "article_ctc", "article_vosk")
    pre = {f"iq_{reader}": kept(iq[reader], start, stop) for reader in READERS}
    shifts = {}
    for delta in SHIFTS:
        streams = {**pre, **{f"article_{reader}": kept(reference[reader], start, stop, delta)
                              for reader in READERS}}
        strict = stats.match(streams, [strict_roles])
        rows = {"+".join(pair): summarize(stats.match(streams, [pair])) for pair in pairs}
        shifts[delta] = dict(strict=summarize(strict), reader_pairs=rows)
        if delta == 0:
            shifts[delta]["strict_events"] = [dict(word_sha256=sha256(w.encode()).hexdigest(), iq_seconds=t)
                                               for w, t in strict]
    return dict(shifts=shifts, qualified=qualified({k: v["strict"] for k, v in shifts.items()}, 2))


def readback_inventory():
    words, counts, seals = {}, {}, {}
    for role in ("iq", "article-1", "article-2"):
        words[role], counts[role], seals[role] = eligible(role)
    for name in ("article-1", "article-2"):
        assert seals[name]["blind_iq"] == previous.digest(HERE / "iq.json")
    return words, counts, seals
