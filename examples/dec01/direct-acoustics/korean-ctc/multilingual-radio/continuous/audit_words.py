"""Independently enumerate timestamp-coincident words, including paired false clocks."""
from collections import defaultdict
from pathlib import Path

import numpy as np

from verify_continuous import HERE, OUT, REG, WINDOWS, independent_am, raw, strong, time_check

PIN = "dca541b8da27cc19a4a8bc337b4cb3e54f7878b281b1da7d67d1decf24c0c989"
NEW = ((38, 51), (54, 57), (76, 95))
EARLIER_CONTROL = "f36b1bf696056afac0d990b5193f32aadb5a5862600c7400b0f789c649a2d7e8"


def by_spelling(tokens):
    times = defaultdict(list)
    for word, t in tokens:
        times[word].append(t)
    return times


def all_pairs(reference, other):
    times = by_spelling(other)
    return [(word, t) for word, t in reference for u in times[word] if abs(t-u) <= 1]


def corroborated(reference, *others):
    sets = [by_spelling(tokens) for tokens in others]
    found = []
    for word, t in reference:
        if len(word) < 2:
            continue
        witnesses = [[v for v in index[word] if abs(v-t) <= 1] for index in sets]
        if any(not candidates for candidates in witnesses):
            continue
        left_edges = {t, *(v for times in witnesses for v in times if v <= t)}
        if any(all(any(lo <= v <= lo+1 for v in times) for times in witnesses) for lo in left_edges):
            found.append((word, t))
    return found


def time_streams(panel, directory, label):
    entry = panel["files"][label]
    return {lang: time_check.parsed(raw.checked(directory/trial["file"], trial["sha256"]), entry["seconds"])
            for lang, trial in entry["trials"].items()}


def stats(tokens):
    return dict(occurrences=len(tokens), multisyllabic=len({w for w, _ in tokens if len(w) > 1}))


def displaced(tokens, duration, offset):
    return [(w, (t+offset) % duration) for w, t in tokens]


def separate_six_second_windows(drm, am, independent):
    reference = time_streams(am, OUT/"am", "am-6")
    secondary = independent[6]["ctc"] + independent[6]["vosk"]
    comparisons = []
    for a, b in WINDOWS[1:]:
        streams = time_streams(drm, OUT/"drm", f"drm-{a}")
        for start in range(b-a-6+1):
            crop = {mode: [(w,t-start) for w,t in words if start <= t < start+6]
                    for mode,words in streams.items()}
            counts = {mode: len(all_pairs(ref,crop[mode])) for mode,ref in reference.items()}
            counts["strict"] = stats(corroborated(reference["ko"], reference["auto"],
                                                crop["ko"], crop["auto"], secondary))["multisyllabic"]
            comparisons.append((a+start, counts))
    idx = np.random.default_rng(20261202).integers(len(comparisons))
    start, selected = comparisons[idx]
    maxima = {key: max(row[key] for _,row in comparisons) for key in selected}
    return dict(possible_starts=len(comparisons), selected_drm_start_seconds=start,
                selected_counts=selected, maximum_counts=maxima)


def run():
    raw.checked(HERE/"word-timing-audit.md", PIN)
    drm_seal = OUT/"drm/hypotheses.json"
    am_seal = OUT/"am/hypotheses.json"
    earlier = strong.read(OUT/"results.json")
    drm, am = strong.read(drm_seal), strong.read(am_seal)
    if (earlier["protocol"] != REG or earlier["drm_hypotheses"] != raw.digest(drm_seal)
            or earlier["am_hypotheses"] != raw.digest(am_seal) or am["sealed_drm_hypotheses"] != raw.digest(drm_seal)):
        raise ValueError("Radio hypothesis chronology changed")
    independent, pins = independent_am(am)
    control = strong.read(raw.checked(strong.OUT/"hypotheses.json", EARLIER_CONTROL))
    if (control["binary_sha256"] != drm["recognizer_binary"] or control["binary_sha256"] != am["recognizer_binary"]
            or control["model_sha256"] != drm["model"] or control["model_sha256"] != am["model"]):
        raise ValueError("Earlier control and continuous recognition assets differ")
    inputs = strong.read(raw.checked(strong.OUT/"inputs.json", control["inputs_sha256"]))["files"]
    for label, seal in (("drm-6",drm), ("drm-6-reverse",drm), ("am-6",am)):
        if inputs[label]["wav_sha256"] != seal["files"][label]["wav_sha256"]:
            raise ValueError("Six-second control WAV differs from the prior run")
    control_meta = inputs["control-stock"]
    raw.checked(strong.OUT/"control-stock.wav",control_meta["wav_sha256"])
    stock = {}
    for lang, trial in control["files"]["control-stock"].items():
        tokens = time_check.parsed(raw.checked(strong.OUT/trial["file"],trial["sha256"]),control_meta["seconds"])
        stock[lang] = [t for w,t in tokens if w == "퍼센트가"]
        if not stock[lang]:
            raise ValueError("Missing independently parsed stock-calibration word")
    rng = np.random.default_rng(20261202)
    results = {}
    am_matched, am_new = set(), set()
    rotated_globally = [set() for _ in range(199)]
    rotated_new = [set() for _ in range(199)]
    for a,b in WINDOWS:
        length = b-a
        d = time_streams(drm, drm_seal.parent, f"drm-{a}")
        r = time_streams(drm, drm_seal.parent, f"drm-{a}-reverse")
        ref = time_streams(am, am_seal.parent, f"am-{a}")
        secondary = independent[a]["ctc"] + independent[a]["vosk"]
        def in_new(t):
            return any(lo <= a+t < hi for lo,hi in NEW)
        evidence = corroborated(ref["ko"],secondary)
        strict = corroborated(ref["ko"],ref["auto"],d["ko"],d["auto"],secondary)
        new_words = {w for w,t in evidence if in_new(t)}
        am_matched.update(w for w,_ in evidence)
        am_new.update(new_words)
        simple = {lang:all_pairs(ref[lang],d[lang]) for lang in ("ko","auto")}
        reverse = {lang:all_pairs(ref[lang],r[lang]) for lang in ("ko","auto")}
        main = earlier["counts"][str(a)]
        if {w for w,_ in main["strict_candidates"]} - {w for w,_ in strict}:
            raise ValueError("One-use scorer reported an impossible candidate")
        for mode, pairs in simple.items():
            if (main["matched"][mode]["occurrences"] > len(pairs)
                  or main["new_35s_matches"][mode]["occurrences"] > sum(in_new(t) for _,t in pairs)):
                raise ValueError("One-use matches exceed all possible time-coincident pairs")
        per_shift = []
        for i, shift in enumerate(rng.uniform(2,length-2,199)):
            false_ref = corroborated(ref["ko"], displaced(secondary,length,shift))
            rotated_globally[i].update(w for w,_ in false_ref)
            rotated_new[i].update(w for w,t in false_ref if in_new(t))
            per_shift.append({
                k:stats(all_pairs(ref[k],displaced(d[k],length,shift)))["occurrences"] for k in ("ko","auto")
            })
        results[str(a)] = dict(seconds=length, all_timed_pairs={m:stats(v) for m,v in simple.items()},
            new_35s_pairs={m:stats([(w,t) for w,t in v if in_new(t)]) for m,v in simple.items()},
            reverse_all_pairs={m:stats(v) for m,v in reverse.items()},
            maximum_199_displaced_all_pairs={k:max(row[k] for row in per_shift) for k in simple},
            strict_before_one_use=stats(strict), multirecognizer_am=stats(evidence),
            multirecognizer_am_new=stats([(w,t) for w,t in evidence if in_new(t)]))
    strong.save(OUT/"timing-audit.json",dict(protocol=PIN, prior_results=raw.digest(OUT/"results.json"),
        audited_drm_sha256=raw.digest(drm_seal),audited_am_sha256=raw.digest(am_seal),independent_models=pins,
        known_stock_wav=control_meta["wav_sha256"],known_stock_word_times=stock,panels=results,
        distinct_multisyllabic_am_over_all=len(am_matched),maximum_over_199_displaced_am=max(map(len,rotated_globally)),
        distinct_multisyllabic_am_over_new=len(am_new),maximum_over_199_displaced_new_am=max(map(len,rotated_new)),
        six_second_separate_window=separate_six_second_windows(drm, am, independent),
        verifier=raw.digest(Path(__file__))))


if __name__ == "__main__":
    run()
