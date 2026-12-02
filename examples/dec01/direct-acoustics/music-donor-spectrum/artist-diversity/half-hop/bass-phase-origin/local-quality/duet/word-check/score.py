"""Score centered Korean word times against closed reference and false-clock arms."""
import json
from pathlib import Path
import re
import unicodedata

import numpy as np

from seal_iq import HERE, digest, save
from score_words import corroborated, decode_row, displaced
from reference_words import CLOCK, IQ

METHODS = ("ctc", "vosk")
SEED = 2026121901


def normalize(text):
    return "".join(re.findall("[가-힣]", unicodedata.normalize("NFC", text)))


def summary(stream):
    return dict(occurrences=len(stream), distinct=len({word for word, _ in stream}),
                timed_words=[[word, time] for word, time in stream])


def main():
    iq_file = HERE / "iq-hypotheses.json"
    ref_file = HERE / "reference-hypotheses.json"
    iq, ref = (json.loads(p.read_bytes()) for p in (iq_file, ref_file))
    assert ref["sealed_iq"] == digest(iq_file) == IQ and ref["reference_clock"] == CLOCK
    assert iq["models"] == ref["models"] and ref["code"] == digest(HERE / "reference_words.py")
    panels = {**iq["arms"], **ref["arms"]}
    assert all(row["samples"] == 40*16000 for row in panels.values())
    streams = {k: decode_row(row, 40, normalize) for k, row in panels.items()}
    reference = [streams[source][method] for source in ("studio", "station") for method in METHODS]
    ref_words = corroborated(*reference)
    anchors = {k: summary(corroborated(stream["ctc"], stream["vosk"])) for k, stream in streams.items()}
    def strict(stream):
        return corroborated(*reference, stream["ctc"], stream["vosk"])
    def shift(seconds):
        return {m: displaced(streams["received"][m], 40, seconds) for m in METHODS}
    offsets = np.random.default_rng(SEED).uniform(2, 38, 199)
    controls = {"phase_scramble": strict(streams["phase_scramble"]),
                "plus_five_seconds": strict(shift(5)), "plus_ten_seconds": strict(shift(10))}
    randomized = [strict(shift(offset)) for offset in offsets]
    all_controls = [*controls.values(), *randomized]
    true = strict(streams["received"])
    true_set = {w for w, _ in true}
    max_wrong = max(len({w for w, _ in stream}) for stream in all_controls)
    wrong_set = {w for stream in all_controls for w, _ in stream}
    accepted = sorted(true_set - wrong_set) if len(true_set) > max_wrong else []
    counts = {k:{m: summary(seq[m])["occurrences"] for m in METHODS} for k, seq in streams.items()}
    single = {m:{
        "with_studio_same_method": summary(corroborated(streams["studio"][m], streams["received"][m])),
        "with_station_same_method": summary(corroborated(streams["station"][m], streams["received"][m])),
        "with_both_reference_readers_on_both_copies": summary(corroborated(*reference, streams["received"][m])),
        "same_method_studio_with_station": summary(corroborated(streams["studio"][m], streams["station"][m])),
    } for m in METHODS}
    results = dict(iq_hypotheses=IQ, reference_hypotheses=digest(ref_file), code=digest(Path(__file__)),
                   predeclared_time_window_s=1, random_displacement_seed=SEED,
                   reader_multisyllabic_occurrences=counts, within_source=anchors, single_reader=single,
                   both_readers_on_both_references=summary(ref_words), strict_received=summary(true),
                   controls={k:summary(v) for k,v in controls.items()},
                   random_199_distinct_counts=np.bincount([len({w for w,_ in s}) for s in randomized]).tolist(),
                   max_distinct_across_controls=max_wrong, any_control_word=sorted(wrong_set),
                   verified_distinct_words=accepted)
    save(HERE / "results.json", results)


if __name__ == "__main__":
    main()
