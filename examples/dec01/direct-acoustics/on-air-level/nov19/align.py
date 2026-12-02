"""Test exact 20 ms timing using native TCX period bounds and historical MP3 periodicity."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import correlate, resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

FRAMES = 5160
SAMPLES = 320
LAGS = np.arange(29, 232)
LABELS = ("A_first_half_search", "B_second_half_search", "V_held_out")
EXPECTED_MP3 = "f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc"
EXPECTED_PROJECTION = "d550cd4b248d926a341b345328911bbfed2b579870f3e46eb9d79108aa042b9b"


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def read_bounds(path):
    with np.load(path, allow_pickle=False) as data:
        ticks = data["ticks"].astype(np.int64)
        values = data["direct_octets"][:, :, [0, 6]].reshape(-1, 2)
        known = data["direct_octet_mask"][:, :, [0, 6]].reshape(-1, 2)
    coords = (ticks[:, None] * 20 + np.arange(20)).ravel()
    if not np.all(np.diff(coords) > 0) or not known[:, 0].any():
        raise ValueError("unordered or absent native slots")
    received = coords[known[:, 0]]
    base = int(received.min())
    n = int(received.max()) - base + 1
    types, modes = np.full(n, -1, np.int16), np.full(n, -1, np.int16)
    catalogue = []
    word, present = np.zeros(7, np.uint8), np.zeros(7, bool)
    present[[0, 6]] = True
    for i in np.flatnonzero(known.all(1)):
        word[[0, 6]] = values[i]
        result = tcx_ltp_pitch_fields(word, present)
        if result:
            bounds = (result["short_lag_samples"], result["long_lag_samples"])
            if bounds not in catalogue:
                catalogue.append(bounds)
            j = int(coords[i]) - base
            types[j] = catalogue.index(bounds)
            modes[j] = int(word[0])
    if not catalogue:
        raise ValueError("no eligible TCX-LTP words")
    return base, types, modes, catalogue


def acoustic_sections(path, clip_start, catalogue):
    command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    pcm = np.frombuffer(subprocess.run(command, check=True, capture_output=True).stdout, "<i2")
    if len(pcm) != FRAMES * SAMPLES or not (0 <= clip_start <= len(pcm) - 420 * SAMPLES):
        raise ValueError("MP3 duration or historical-only clip start mismatch")
    core = resample_poly(pcm.astype(np.float64), 4, 5)
    starts = (np.arange(FRAMES) - 1) * SAMPLES
    stops = starts + 3 * SAMPLES
    mid = (starts + stops) // 2
    half_start = (mid // (len(pcm)//2)) * (len(pcm)//2)
    block_start = (mid // 160000) * 160000
    guard = (clip_start - 2 * 16000, clip_start + 420*SAMPLES + 2*16000)
    allowed = ((starts >= half_start) & (stops <= half_start + len(pcm)//2)
               & (starts >= 0) & (stops <= len(pcm)) & ((stops <= guard[0]) | (starts >= guard[1])))
    search = (starts >= block_start) & (stops <= block_start + 96000)
    validation = (starts >= block_start + 96000) & (stops <= block_start + 160000)
    sections = np.stack((allowed & search & (mid < len(pcm)//2),
                         allowed & search & (mid >= len(pcm)//2), allowed & validation))
    if np.any(sections.sum(0) > 1):
        raise ValueError("overlapping timing sections")
    bins = [((LAGS >= a) & (LAGS <= b)) | ((LAGS >= c) & (LAGS <= d)) for (a, b), (c, d) in catalogue]
    compatibility = np.zeros((len(bins), FRAMES))
    usable = np.zeros(FRAMES, bool)
    for i in np.flatnonzero(sections.any(axis=0)):
        start = (i - 1) * 256
        x = core[start:start + 768]
        x = x - np.mean(x)
        spectrum = np.fft.rfft(x, n=1536)
        ac = np.fft.irfft(abs(spectrum)**2, n=1536)[LAGS]
        energies = np.r_[0., np.cumsum(x*x)]
        norm = np.sqrt(np.maximum(0., energies[768 - LAGS] * (energies[768] - energies[LAGS])))
        corr = np.divide(ac, norm, out=np.full_like(ac, -np.inf), where=norm > 0)
        peak = corr.max()
        if not np.isfinite(peak) or peak < 0.5:
            continue
        supported = np.array([corr[interval].max() for interval in bins])
        if not np.isfinite(supported).all():
            continue
        usable[i] = True
        compatibility[:, i] = supported - peak
    count_before = sections.sum(axis=1).tolist()
    sections &= usable
    labels = np.zeros((len(sections), *compatibility.shape))
    for j, use in enumerate(sections):
        if use.any():
            labels[j][:, use] = compatibility[:, use] - np.mean(compatibility[:, use], axis=1, keepdims=True)
    detail = dict(mp3_pcm_sha256=sha256(pcm.tobytes()).hexdigest(), mp3_samples=len(pcm),
                  clip_start_sample=clip_start, clip_length_samples=420*SAMPLES,
                  excluded_sample_interval=list(guard), section_windows_before_periodicity_threshold=count_before,
                  usable_acoustic_windows=sections.sum(axis=1).tolist())
    return sections, labels, detail


def permutations(types, modes):
    for draw in range(63):
        rng = np.random.default_rng([20261219, draw])
        shuffled = types.copy()
        for mode in np.unique(modes[modes >= 0]):
            rows = np.flatnonzero(modes == mode)
            blocks = [rows[start:start+25] for start in range(0, len(rows), 25)]
            order = np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])
            shuffled[rows] = types[order]
        yield shuffled


def compare(base, types, modes, sections, labels):
    native = len(types)
    origins = np.arange(-60, native - FRAMES + 61)
    indices = origins + FRAMES - 1
    if len(origins) < 2:
        raise ValueError("RF timeline too short")
    nfft = next_fast_len(native + FRAMES - 1)
    # In the full convolution, bin j + (FRAMES - 1) is MP3 frame zero at native offset j.
    template = rfft(labels[:, :, ::-1], n=nfft)
    denominators = np.array([np.rint(correlate((types >= 0).astype(float), s.astype(float),
                             mode="full", method="fft")[indices]).astype(int) for s in sections])
    eligible = denominators >= np.maximum(100, np.ceil(.1 * sections.sum(1)))[:, None]

    def scores(assigned):
        channels = assigned[None, :] == np.arange(labels.shape[1])[:, None]
        products = template * rfft(channels, n=nfft)[None, :, :]
        total = irfft(products.sum(axis=1), n=nfft)[:, indices]
        return np.divide(total, denominators, where=eligible, out=np.full_like(total, -np.inf))

    observed = scores(types)
    maxima = [scores(perm).max(axis=1) for perm in permutations(types, modes)]
    null = np.array(maxima).T
    records, tops = {}, []
    for j, name in enumerate(LABELS):
        values = observed[j]
        candidates = np.flatnonzero(eligible[j])
        record = dict(eligible_origins=len(candidates),
                      shuffle_maxima=[float(v) if np.isfinite(v) else None for v in null[j]])
        records[name] = record
        if not len(candidates):
            tops.append(None)
            record["passes_section_gates"] = False
            continue
        order = candidates[np.argsort(-values[candidates], kind="stable")]
        peak = int(order[0])
        tops.append(base + int(origins[peak]))
        distant = candidates[np.abs(candidates - peak) >= 10]
        neighbors = [k for k in (peak-1, peak+1) if 0 <= k < len(values) and eligible[j, k]]
        near_gap = float(values[peak] - values[neighbors].max()) if len(neighbors) == 2 else None
        far_gap = float(values[peak] - values[distant].max()) if len(distant) else None
        maximum = float(values[peak])
        unique = len(order) == 1 or maximum - values[order[1]] > 1e-10
        record.update(best_coordinate=tops[-1], score=maximum, paired_frames=int(denominators[j, peak]),
                      top=[dict(coordinate=base+int(origins[k]), score=float(values[k]), frames=int(denominators[j,k]))
                           for k in order[:8]],
                      runner_up_gap=maximum-float(values[order[1]]) if len(order)>1 else None,
                      immediate_neighbor_margin=near_gap, nonlocal_margin=far_gap,
                      local_neighbors=[dict(coordinate=base+int(origins[k]), score=float(values[k])) for k in neighbors],
                      exceeds_all_shuffled_maxima=bool(np.all(maximum > null[j])),
                      passes_section_gates=bool(unique and maximum > .02 and near_gap is not None and near_gap >= .0001
                                                and far_gap is not None and far_gap >= .01 and np.all(maximum > null[j])))
    accepted = len(set(tops)) == 1 and tops[0] is not None and all(s["passes_section_gates"] for s in records.values())
    return dict(accepted=accepted, native_coordinate_at_mp3_frame_zero=tops[0] if accepted else None,
                best_offsets_by_section=dict(zip(LABELS, tops)), native_candidate_range=[base+int(origins[0]),base+int(origins[-1])],
                candidate_count=len(origins), sections=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip-start-sample", required=True, type=int,
                        help="verified historical-only WAV start in the 16 kHz MP3 PCM")
    parser.add_argument("--projection", type=Path, default=ROOT/"work/dec01-iq/nov19-level/receiver/transport/direct-slots.npz")
    parser.add_argument("--mp3", type=Path, default=ROOT/"examples/nov19/mothers-voice.mp3")
    parser.add_argument("--output", type=Path, default=HERE/"alignment.json")
    args = parser.parse_args()
    if fingerprint(args.mp3) != EXPECTED_MP3 or fingerprint(args.projection) != EXPECTED_PROJECTION:
        raise ValueError("published recording or projection changed")
    base, types, modes, catalogue = read_bounds(args.projection)
    sections, labels, detail = acoustic_sections(args.mp3, args.clip_start_sample, catalogue)
    result = compare(base, types, modes, sections, labels)
    result.update(method="predeclared TCX-LTP bounds vs out-of-passage MP3 periodicity, integer frame only",
                  native_range=[base, base+len(types)-1], native_pitch_frames=int(np.sum(types >= 0)),
                  native_eligible_mode_counts=dict(Counter(f"0x{m:02x}" for m in modes[modes >= 0])),
                  pitch_class_count=len(catalogue), acoustic_provenance=detail,
                  projection_sha256=EXPECTED_PROJECTION, mp3_sha256=EXPECTED_MP3,
                  script_sha256=fingerprint(Path(__file__)), protocol_sha256=fingerprint(HERE/"alignment-protocol.md"),
                  pitch_reader_sha256=fingerprint(ROOT/"scripts/evs_direct_tcx_pitch.py"))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
