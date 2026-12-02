"""Independently count every target bit mismatch on the two archived station clocks."""
from collections import Counter
from fractions import Fraction
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / ".git").is_dir())
WORK = ROOT / "work/dec02-spectrum/nov19-daily-clock"
CLOCKS = ("04_17_21", "23_05_37")
TARGETS = {"170940": ((8, 23), (24, 34), (36, 46)),
           "173139": ((151, 175), (183, 207), (223, 247))}
STEP = Fraction(13, 105)
DELTA = Fraction(5774, 5)
SHIFTS = tuple(d * s for d in (30, 60, 120, 300, 600) for s in (-1, 1))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def scan(series, source, seconds):
    a, b = (round(Fraction(t) / STEP) for t in seconds)
    query = source[a:b]
    n = len(series) - len(query) + 1
    counts = np.zeros(n, dtype=np.uint16)
    xor = np.empty(n, dtype=np.uint32)
    ones = np.empty(n, dtype=np.uint8)
    # Each vector holds one query word against every possible archive origin.
    # A maximum total of 32 bits per word fits these registered durations.
    if len(query) != b-a or 32 * len(query) > np.iinfo(counts.dtype).max:
        raise ValueError("Incomplete query or inappropriate count storage")
    for col, word in enumerate(query):
        np.bitwise_xor(series[col:col+n], word, out=xor)
        np.bitwise_count(xor, out=ones)
        counts += ones
    best = int(np.argmin(counts))
    ties = np.flatnonzero(counts == counts[best])
    direct = sum((int(x) ^ int(y)).bit_count() for x, y in zip(series[best:best+len(query)], query))
    if direct != counts[best]:
        raise ValueError("Scalar minimum check failed")
    hits = np.flatnonzero(counts <= (len(query) * 32) // 5)
    mask = np.zeros(n, dtype=bool)
    retained = []
    radius = round(5 / STEP)
    for i in sorted(hits.tolist(), key=lambda i: (counts[i], i)):
        if not mask[i]:
            retained.append(i)
            mask[max(0, i-radius):i+radius+1] = True
    return dict(studio_s=list(seconds), codes=len(query), placements=n,
                best_archive_code=best, tied_minima=len(ties), best_wrong_bits=direct,
                compared_bits=32*len(query), best_song_zero_s=float((best-a)*STEP),
                hits_before_merge=len(hits), matching_song_zero_codes=sorted(i-a for i in retained))


def clocks(scans):
    starts = [r["matching_song_zero_codes"] for r in scans]
    return [s for s in starts[0] if all(any(abs(c-s)*STEP <= Fraction(1, 2) for c in hold)
                                           for hold in starts[1:])]


def count(duet, solo, expected):
    return sum(abs((b-a)*STEP-expected) <= Fraction(3, 4) for a in duet for b in solo)


def positive(tracks):
    # Known origins and five flipped bits per 32-bit code, with random background.
    # Both tracks are inserted in different non-overlapping regions of the same clock.
    rng = np.random.default_rng(20261119)
    places = {"170940": 613, "173139": 613 + round(DELTA / STEP)}
    noise = rng.integers(0, 1 << 32, places["173139"] + len(tracks["173139"]) + 50, dtype=np.uint32)
    for key, signal in tracks.items():
        p = places[key]
        mask = np.full(len(signal), np.uint32(0x01041041), dtype=np.uint32)
        noise[p:p+len(signal)] = signal ^ mask
    out = {}
    for k in TARGETS:
        rows = [scan(noise, tracks[k], win) for win in TARGETS[k]]
        if clocks(rows) != [places[k]] or any(
            r["best_wrong_bits"] != 5*r["codes"] or r["best_archive_code"] - round(r["studio_s"][0]/STEP) != places[k]
            for r in rows):
            raise ValueError("Known-origin distorted-code positive failed")
        out[k] = dict(inserted_song_zero_code=places[k], recovered_song_zero_codes=clocks(rows),
                      wrong_bits=[r["best_wrong_bits"] for r in rows])
    if count(*[[places[k]] for k in TARGETS], DELTA) != 1:
        raise ValueError("Known counter spacing not recovered")
    return out


def from_seconds(seconds):
    n = round(seconds / float(STEP))
    if abs(n * float(STEP)-seconds) > 1e-7:
        raise ValueError("Invalid reported code time")
    return n


def check(row, existing):
    reported = existing["best"]
    if (row["codes"] != existing["codes"] or row["placements"] != existing["placements"]
        or row["best_wrong_bits"] != reported["bit_errors"]
        or row["best_archive_code"] != from_seconds(reported["archive_query_start_s"])
        or abs(row["best_song_zero_s"]-reported["archive_song_zero_s"]) > 1e-7
        or row["hits_before_merge"] != existing["matching_positions_before_merge"]
        or row["matching_song_zero_codes"] != [from_seconds(r["archive_song_zero_s"]) for r in existing["occurrences"]]):
        raise ValueError("Archive target placement differs between independent methods")


def main():
    primary_file = HERE / "results.json"
    primary = json.loads(primary_file.read_bytes())
    if digest(HERE/"protocol.md") != primary["protocol"]:
        raise ValueError("Registration changed")
    pins = primary["archive_inputs"]
    if set(pins["sources"]) != set(CLOCKS) or digest(WORK/"tracks.npz") != pins["track_codes"]:
        raise ValueError("Incomplete archive or performance input")
    with np.load(WORK/"tracks.npz", allow_pickle=False) as archive:
        tracks = {k: archive[k] for k in TARGETS}
    simulated = positive(tracks)
    acoustic = primary["performance_control"]
    valid_acoustic = {}
    for key, case in acoustic.items():
        valid_acoustic[key] = any(
            abs(v["song_zero_s"]) <= .5 and len(v["window_bit_errors"]) == 3
            and max(v["window_bit_errors"]) <= .2
            and max(abs(t-v["song_zero_s"]) for t in v["window_offsets"]) <= .5
            for v in case["known_zero"])
    if set(acoustic) != set(TARGETS):
        raise ValueError("Missing bandlimited positive")
    paired = 0
    aggregate_wrong = Counter()
    output = {}
    for clock in CLOCKS:
        data = np.load(WORK/(clock+".npy"), allow_pickle=False, mmap_mode="r")
        sha = sha256(data).hexdigest()
        if data.dtype != np.uint32 or sha != pins["sources"][clock]["fingerprint_sha256"]:
            raise ValueError("Different daily fingerprint")
        cases, origins = {}, {}
        prev = primary["results"][clock]
        for key, windows in TARGETS.items():
            rows = [scan(data, tracks[key], win) for win in windows]
            for new, old in zip(rows, prev["targets"][key]["windows"], strict=True):
                check(new, old)
            cases[key] = rows
            origins[key] = clocks(rows)
            if origins[key] != [from_seconds(v["song_zero_s"]) for v in prev["targets"][key]["qualified"]]:
                raise ValueError("Holdout-qualified song origins differ")
        correct = count(*origins.values(), DELTA)
        if correct != len(prev["accepted_spacing_pairs"]):
            raise ValueError("Paired clock disagreement")
        paired += correct
        displaced = {}
        for alternative in [DELTA+offset for offset in SHIFTS] + [-DELTA]:
            n = count(*origins.values(), alternative)
            label = str(float(alternative))
            if n != prev["displaced_pair_counts"][label]:
                raise ValueError("Wrong-clock test differs")
            aggregate_wrong[label] += n
            displaced[label] = n
        output[clock] = dict(code_sha256=sha, targets=cases, qualified_codes=origins,
                             correct_pairs=correct, displaced_pairs=displaced)
        print("verified", clock, flush=True)
    worst = max(aggregate_wrong.values())
    qualified = all(valid_acoustic.values()) and paired == 1 and worst == 0
    if worst != primary["max_displaced_pairs"] or qualified != (primary["accepted_clock"] is not None):
        raise ValueError("Final clock decision differs")
    result = dict(code=digest(Path(__file__)), primary=digest(primary_file), protocol=primary["protocol"],
                  independent_distorted_code_positive=simulated, recorded_aac_control_gates=valid_acoustic,
                  controlled_bit_flips_per_code=5, archive_targets=output,
                  correctly_spaced_pairs=paired, maximum_displaced_pairs=worst,
                  clock_qualified=qualified)
    with (HERE/"verification.json").open("w") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
