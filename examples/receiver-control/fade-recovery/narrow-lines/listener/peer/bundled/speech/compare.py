"""Compare graph-free speech on both independent broadcast clocks without a raw output file."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from check_peer import OUT, SOURCES, octet_overlap, native, peer
from kcbs_harmonic_speech import CHUNK_WORDS, RATE, WORD, blocks, received_pitch


def raw_slices(x, pitch, eligible, origin):
    """Walk original and revised samples in order using the production's true pitch run boundaries."""
    for group in np.split(np.arange(len(eligible)), np.flatnonzero(np.diff(eligible)) + 1):
        lo, hi = int(group[0]), int(group[-1]) + 1
        if eligible[lo]:
            yield from blocks(x, pitch, lo, hi, origin)
        else:
            for i in range(lo, hi, CHUNK_WORDS):
                yield i * WORD, x[i*WORD:min(hi, i+CHUNK_WORDS)*WORD]


def stream(radio, case, first, size):
    report = peer.read(radio / "estimated-speech/report.json")
    row, = report["files"]
    source = radio / "estimated-speech" / row["file"]
    assert peer.digest(source) == row["sha256"] and report["projection_sha256"] == case["receipt"]["projection"]
    rate, x = wavfile.read(source, mmap=True)
    assert rate == RATE and x.dtype == np.int16 and x.ndim == 1 and x.size == WORD * row["timeline_slots"]
    origin = row["first_native_tick"] * 20 + row["first_slot"]
    presence = np.zeros(row["timeline_slots"], dtype=bool)
    for i, n in row["received_ranges"]:
        presence[i:i+n] = True
    np.testing.assert_array_equal(origin + np.flatnonzero(presence), case["coords"])
    ids, hz = received_pitch(radio)
    take = np.isin(ids, case["coords"], assume_unique=True)
    pitch = np.full(len(presence), np.nan)
    pitch[ids[take] - origin] = hz[take]
    eligible = np.isfinite(pitch) & x.reshape(-1, WORD).any(axis=1)
    begin = int(first - origin) * WORD
    end = begin + size * WORD
    assert 0 <= begin < end <= x.size
    peak = 0.
    overlap = np.empty(end - begin, dtype=float)
    done = 0
    for index, result in raw_slices(x, pitch, eligible, origin):
        assert done == index
        done += len(result)
        peak = max(peak, -float(result.min()), float(result.max()))
        low, high = max(index, begin), min(done, end)
        if high > low:
            overlap[low - begin:high - begin] = result[low - index:high - index]
    assert done == len(x)
    gain = min(1., 31456 / max(1., peak))
    output = np.rint(overlap * gain).astype("<i2").reshape(-1, WORD)
    sl = slice(begin // WORD, end // WORD)
    missing = ~presence[sl]
    assert not output[missing].any()
    receipt = dict(base_wav=peer.digest(source), source_iq=case["receipt"]["input_sha256"], native_projection=report["projection_sha256"],
                   base_complete_samples=len(x), full_peak_before_headroom=peak, gain=gain, full_harmonic_words=int(eligible.sum()),
                   covered_words=int(presence[sl].sum()), preserved_gap_samples=int(missing.sum()) * WORD,
                   overlap_pcm_sha256=sha256(output.tobytes()).hexdigest(), overlap_peak=max(-int(output.min()), int(output.max())))
    return output, x[begin:end].reshape(-1, WORD), pitch[sl], receipt


def level(a, b, ia, ib, scale):
    x = a[ia].astype(float).ravel()
    y = b[ib].astype(float).ravel()
    return dict(member_over_edogawa_rms=float(np.linalg.norm(x) / np.linalg.norm(y)),
                relative_error_before=float(np.linalg.norm(y - x) / np.linalg.norm(x)),
                multiplier=scale, relative_error_after=float(np.linalg.norm(y * scale - x) / np.linalg.norm(x)))


def main():
    left, right = (native(n) for n in SOURCES)
    prior = peer.read(HERE.parents[1] / "results.json")
    complete = np.intersect1d(left["coords"], right["coords"])
    inside = complete[peer.interior(complete, 50)]
    after = np.intersect1d(inside + 250, right["coords"][peer.interior(right["coords"], 50)])
    fixed = after - 250
    p = prior["contiguous_interior"]["example_first_word"]
    reference = np.arange(p, p + 400)
    ranges = {"all": (complete, complete), "interior": (inside, inside), "matched": (fixed, fixed),
              "five_seconds_later": (fixed, after), "selected_8s": (reference, reference)}
    first, last = right["coords"][[0, -1]]
    size = int(last - first) + 1
    dy, y_base, y_pitch, my = stream(OUT / "stable-edogawa/radio", right, first, size)
    actual = OUT / "stable-edogawa/speech-001.wav"
    y, rate = sf.read(actual, dtype="int16")
    doc = peer.read(OUT / "stable-edogawa/report.json")
    signed, = doc["speech"]["files"]
    assert rate == RATE and peer.digest(actual) == signed["sha256"] and my["gain"] == signed["gain"]
    np.testing.assert_array_equal(y.reshape(-1, WORD), dy)
    assert signed["harmonic_words"] == my["full_harmonic_words"]
    dx, x_base, x_pitch, mx = stream(OUT / "member/radio", left, first, size)
    assert octet_overlap(left, right) == prior["native_comparison"]["shared_equal_direct_octets"]
    result = dict(verifier=peer.digest(Path(__file__)), harmonic_model=peer.digest(peer.ROOT / "scripts/kcbs_harmonic_speech.py"),
                  peer_receipt=peer.digest(HERE.parents[1] / "results.json"), edogawa_full_wav=peer.digest(actual),
                  actual_edogawa_samples_reproduced=y.size, member=mx, edogawa=my, first_word=int(first), overlap_words=size,
                  all_shared_equal_direct_octets=octet_overlap(left, right), shared_complete_words=len(complete), estimates={})
    fixed_i = fixed - first
    for arm, a, b in (("bundled_pitch", dx, dy), ("bundled_base", x_base, y_base)):
        measures = {key: peer.metrics(a[u-first], b[v-first]) for key, (u, v) in ranges.items()}
        measures["actual_headroom_correction"] = level(a, b, fixed_i, fixed_i, mx["gain"] / my["gain"] if arm == "bundled_pitch" else 1.)
        left_i, right_i = np.array_split(fixed_i, 2)
        fitted = float(np.linalg.norm(a[left_i].astype(float)) / np.linalg.norm(b[left_i].astype(float)))
        measures["earlier_half_rms_applied_to_later"] = level(a, b, right_i, right_i, fitted)
        am, bm = np.isfinite(x_pitch[fixed_i]), np.isfinite(y_pitch[fixed_i])
        measures["by_pitch_on_matched"] = {}
        for label, keep in (("both", am & bm), ("neither", ~am & ~bm), ("one", am ^ bm)):
            j = fixed_i[keep]
            measures["by_pitch_on_matched"][label] = peer.metrics(a[j], b[j])
        result["estimates"][arm] = measures
    common_finite = np.isfinite(x_pitch[fixed_i]) & np.isfinite(y_pitch[fixed_i])
    result["pitch_on_matched"] = dict(both=int(common_finite.sum()),
        exactly_equal_hz=int((x_pitch[fixed_i][common_finite] == y_pitch[fixed_i][common_finite]).sum()))
    result["previous_contextual_matched"] = prior["pcm"]["speech"]["same_coordinates"]
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
