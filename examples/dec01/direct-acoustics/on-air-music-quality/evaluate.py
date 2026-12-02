"""Offline comparison of two separate IQ-only acoustic estimates with a published reconstruction."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess

import numpy as np
from scipy.stats import spearmanr
from threadpoolctl import threadpool_limits

from predict import HERE, PROJECTIONS, digest, infer_one, model, train

PERCENT = (0, 2, 5, 10, 25, 50, 75)
START, STOP = 260, 860
NOV = model.ROOT / "examples/nov27"
LOST = struct.pack("<HH", 0x6b20, 0)


def stock_decode(stream, rate_khz, *, historical_16khz=False):
    """Run full decoder history. The bitstream and PCM use anonymous Linux memory files."""
    binary = model.ROOT / "work/evs_gcc_independent/EVS_dec"
    with os.fdopen(os.memfd_create("programme-control"), "w+b") as bits, os.fdopen(os.memfd_create("pcm-control"), "w+b") as pcm:
        bits.write(stream)
        bits.flush()
        flags = ["-q", "-no_delay_cmp"] if historical_16khz else ["-q"]
        run = subprocess.run([binary, *flags, str(rate_khz), f"/proc/self/fd/{bits.fileno()}", f"/proc/self/fd/{pcm.fileno()}"],
                             capture_output=True, pass_fds=(bits.fileno(), pcm.fileno()))
        if run.returncode:
            raise RuntimeError(run.stderr.decode(errors="replace")[-1000:])
        pcm.seek(0)
        return np.frombuffer(pcm.read(), "<i2")


def reference():
    published = json.loads((NOV / "replay.json").read_text())
    ids = []
    classes = []
    ledger = NOV / "frames.csv"
    if digest(ledger) != published["frames_csv_sha256"]:
        raise ValueError("published ledger mismatch")
    with ledger.open() as f:
        for i, row in enumerate(csv.DictReader(f)):
            if Decimal(row["time_seconds"]) * 50 != i:
                raise ValueError("ledger time gap")
            ids.append(60*int(row["counter"]) + 20*int(row["phase"]) + 4*int(row["cycle"]) + int(row["position"]) - 1)
            classes.append(row["source"])
    expected = published["streams"]["programme"]
    packed = NOV / expected["file"]
    if digest(packed) != expected["compressed_sha256"]:
        raise ValueError("compressed reference mismatch")
    data = gzip.decompress(packed.read_bytes())
    if sha256(data).hexdigest() != expected["g192_sha256"]:
        raise ValueError("programme stream mismatch")
    blocks, good = [], []
    k = 0
    while k < len(data):
        sync, bits = struct.unpack_from("<HH", data, k)
        if (sync, bits) not in ((0x6b21,264), (0x6b20,0)):
            raise ValueError("invalid historical frame")
        end = k + 4 + 2*bits
        if end > len(data):
            raise ValueError("short historical frame")
        blocks.append(data[k:end])
        good.append(sync == 0x6b21)
        k = end
    good = np.array(good)
    if (len(blocks) != 1500 or len(ids) != len(blocks) or not np.all(np.diff(ids) == 1)
            or not np.array_equal(good, np.array(classes) != "erasure") or not good[START:STOP].all()):
        raise ValueError("unexpected historical reference layout")
    control = stock_decode(data, 16, historical_16khz=True)
    if sha256(control.tobytes()).hexdigest() != expected["pcm_sha256"]:
        raise ValueError("16 kHz reference mismatch")
    pcm = stock_decode(data, 32)
    if pcm.shape != (len(ids)*model.HOP,):
        raise ValueError("32 kHz reference duration mismatch")
    info = dict(historical_stream_sha256=expected["g192_sha256"], compressed_sha256=digest(packed),
                ledger_sha256=digest(ledger), published_16khz_pcm_sha256=expected["pcm_sha256"],
                decoded_32khz_pcm_sha256=sha256(pcm.tobytes()).hexdigest(), evidence=dict(Counter(classes)),
                fixed_reference_seconds=[5.20, 17.20], fixed_reference_samples=[START*640, STOP*640],
                fixed_reference_coordinates_inclusive=[ids[START], ids[STOP-1]],
                fixed_reference_evidence=dict(Counter(classes[START:STOP])))
    return np.array(ids), np.array(classes), pcm, blocks, good, info


def lsd(x, ref):
    """A1 low-band metric with one independent 20-ms FFT per eligible target frame."""
    x, ref = x.astype(np.float32), ref.astype(np.float32)
    active = np.sum(ref**2, axis=1) > model.HOP * (32768 * 10 ** (-60 / 20)) ** 2
    if not active.any():
        return None, 0
    win = np.hanning(model.HOP).astype(np.float32)
    def db(frame):
        return 20*np.log10(np.abs(np.fft.rfft(frame[active]*win, axis=1))+1)
    err = db(x) - db(ref)
    f = np.fft.rfftfreq(model.HOP, 1/model.RATE)
    return float(np.sqrt(np.mean(err[:, (f >= 50) & (f < 8000)]**2, axis=1)).mean()), int(active.sum())


def correlation(x, y):
    if len(x) < 2 or not np.ptp(x) or not np.ptp(y):
        return None
    return float(spearmanr(x, y).statistic)


def ranges(coords):
    if not len(coords):
        return []
    return [[int(s[0]), int(s[-1])] for s in np.split(coords, np.flatnonzero(np.diff(coords) != 1)+1)]


def assess(native, ids, classes, pcm, ref_bands):
    coords = native["coordinates"]
    a, b = ids[START], ids[STOP-1]
    inside = (coords >= a) & (coords <= b)
    valid = inside & native["interior"]
    scored = np.flatnonzero(valid)
    ref_slots = np.searchsorted(ids, coords[scored])
    if not np.array_equal(ids[ref_slots], coords[scored]):
        raise ValueError("reference mismatch for scored slot")
    record = dict(capture_complete_projection_slots=len(coords), capture_contiguous_runs=native["runs"],
                  excerpt_frames=STOP-START, received_excerpt_frames=int(inside.sum()),
                  missing_excerpt_frames=STOP-START-int(inside.sum()), excluded_context_frames=int(inside.sum()-valid.sum()),
                  scoreable_frames=len(scored), scoreable_seconds=len(scored)/50,
                  scored_native_coordinate_ranges_inclusive=ranges(coords[scored]),
                  scored_reference_slot_ranges_inclusive=ranges(ref_slots),
                  scored_evidence=dict(Counter(classes[ref_slots])))
    if not len(scored):
        return record, ref_slots
    target = pcm.reshape(-1, model.HOP)[ref_slots]
    target_rms = np.sqrt(np.mean(target.astype(np.float64)**2, axis=1))
    truth = ref_bands[ref_slots].astype(np.float64)
    arms = {}
    for name, arm in native["arms"].items():
        band = arm["log_bands"][scored].astype(np.float64)
        rounded = np.rint(arm["waveform"][scored])
        q = np.clip(rounded, -32768, 32767).astype("<i2")
        loss, active = lsd(q, target)
        error = band-truth
        error -= error.mean(axis=1, keepdims=True)
        arms[name] = dict(low_band_lsd_db=loss, active_frames=active,
                          mean_log_band_level_spearman=correlation(band.mean(1), truth.mean(1)),
                          rendered_rms_spearman=correlation(np.sqrt(np.mean(q.astype(np.float64)**2, axis=1)), target_rms),
                          centered_spectral_rmse_db=float(20/np.log(10)*np.median(np.sqrt(np.mean(error**2, axis=1)))),
                          clipped_fraction=float(np.mean((rounded < -32768) | (rounded > 32767))),
                          predicted_log_bands_sha256=sha256(band.astype("<f4").tobytes()).hexdigest(),
                          in_memory_waveform_sha256=sha256(q.tobytes()).hexdigest())
    record["arms"] = arms
    return record, ref_slots


def erasure_curves(blocks, good, reference_pcm, results, subsets):
    ref = reference_pcm.reshape(-1, model.HOP)
    samples = [np.random.default_rng([20261212, draw]).random(len(blocks)) for draw in range(3)]
    for ch, subset in subsets.items():
        if len(subset):
            results[ch]["erasure_curve_lsd_db"] = {}
    for percentage in PERCENT:
        measurements = {ch:[] for ch in subsets}
        for variates in samples:
            audio = ref
            if percentage:
                drop = good & (variates < percentage/100)
                stream = b"".join(LOST if remove else block for remove,block in zip(drop, blocks, strict=True))
                audio = stock_decode(stream, 32).reshape(ref.shape)
            for ch, subset in subsets.items():
                if len(subset):
                    value, _ = lsd(audio[subset], ref[subset])
                    measurements[ch].append(value)
        for ch, vals in measurements.items():
            if vals:
                results[ch]["erasure_curve_lsd_db"][str(percentage)] = dict(draws=vals, mean=float(np.mean(vals)))
    for ch, subset in subsets.items():
        if not len(subset):
            continue
        curve = [results[ch]["erasure_curve_lsd_db"][str(k)]["mean"] for k in PERCENT]
        monotone = bool(np.all(np.diff(curve) > 0))
        results[ch]["strictly_increasing_calibration"] = monotone
        for arm in results[ch]["arms"].values():
            observed = arm["low_band_lsd_db"]
            if monotone:
                arm["equivalent_extra_erasure_percent"] = ">75" if observed > curve[-1] else float(np.interp(observed, curve, PERCENT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a1", type=Path, default=model.BASELINE)
    parser.add_argument("--native", type=Path, default=model.ROOT/"work/dec01-iq/nov27-research")
    parser.add_argument("--output", type=Path, default=HERE/"receipt.json")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        trained, donors = train(args.a1)
        estimates, origins = {}, {}
        for ch, (iq_hash, projection_hash) in PROJECTIONS.items():
            iq = args.native / f"KCBS2_20261127T061722Z_{ch}kHz_IQ.wav"
            projection = args.native / f"rf-{ch}/transport/direct-slots.npz"
            if digest(iq) != iq_hash or digest(projection) != projection_hash:
                raise ValueError(f"{ch} IQ/projection differs from existing replay")
            estimates[ch] = infer_one(trained, projection)
            origins[ch] = dict(iq=iq.name, iq_sha256=iq_hash, native_projection_sha256=projection_hash)
        # Reference data are first read here, after both independent predictions have been finalized.
        ids, classes, pcm, blocks, good, info = reference()
        bands = model.spectral_labels(pcm)
        results, subsets = {}, {}
        for ch, estimate in estimates.items():
            results[ch], subsets[ch] = assess(estimate, ids, classes, pcm, bands)
            results[ch]["source"] = origins[ch]
        erasure_curves(blocks, good, pcm, results, subsets)
    files = [Path(__file__), HERE/"predict.py", HERE/"protocol.md", model.HERE/"score.py", model.PREPARER,
             model.ROOT/"scripts/evs_direct_acoustics.py",model.ROOT/"work/evs_gcc_independent/EVS_cod",
             model.ROOT/"work/evs_gcc_independent/EVS_dec"]
    receipt = dict(study="Single-frequency November 27 IQ spectral estimates vs historical reconstruction",
                   primary_khz=3205, donors=donors, historical_reference=info, receivers=results,
                   hashes={str(p.relative_to(model.ROOT)):digest(p) for p in files})
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
