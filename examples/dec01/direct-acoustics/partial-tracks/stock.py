"""Verify partial-track observations against the A1 stock before-shaping traces."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_pulses import fixed_codebook_pulses

PROTOCOL = "89943de92a2f7b50a11314b50a5a655afd171a0e7637e2eaeb5e20aef8241b52"
NAMES = ("librivox-ko-hyun-01", "librivox-en-spc160-duringmusic",
         "librivox-en-spc160-withaflower", "librivox-en-spc160-anticipation")
TRACE_DTYPE = [("frame", "<i4"), ("subframe", "<i4"), ("mode", "<i4"), ("x", "<f4", (64,))]
VISIBLE = np.arange(33) % 3 != 1


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_input(source, trace, old):
    stream = source / "stream.192"
    if digest(stream) != old["stream_sha256"]:
        raise ValueError("unexpected A1 G.192 stream")
    pcm = digest(trace / "stock.pcm")
    if pcm != old["stock_pcm_sha256"] or digest(trace / "native.pcm") != pcm:
        raise ValueError("trace did not reproduce the stock PCM")
    raw = np.fromfile(stream, dtype="<u2").reshape(-1, 266)
    if len(raw) != old["frames"] or not np.all(raw[:, 0] == 0x6b21) or not np.all(raw[:, 1] == 264):
        raise ValueError("invalid good-word timeline")
    direct = np.zeros((len(raw), 33), dtype=np.uint8)
    selected = raw[:, 2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(selected, (0x7f, 0x81)).all():
        raise ValueError("invalid G.192 symbol")
    direct[:, VISIBLE] = np.packbits(selected == 0x81, axis=1)
    known = np.broadcast_to(VISIBLE, direct.shape)
    mode = direct[:, 0]
    eligible = np.flatnonzero(np.isin(mode & 0xfc, (0x50, 0x58)))
    frames = np.repeat(eligible, 4)
    subs = np.tile(np.arange(4), len(eligible))
    records = np.fromfile(trace / "oracle-vector.bin", dtype=TRACE_DTYPE)
    if (not np.array_equal(records["frame"], frames) or not np.array_equal(records["subframe"], subs)
            or not np.array_equal(records["mode"], mode[frames])):
        raise ValueError("stock subframe coordinate or mode mismatch")
    x = records["x"]
    if not np.isin(x, (-2., -1., 0., 1., 2.)).all():
        raise ValueError("nonintegral or out-of-range stock unshaped pulses")
    return direct, known, frames, subs, x.astype(np.int8)


def counts(x, baseline, observed):
    extra = observed & ~baseline
    squares = x.astype(np.int16)**2
    return dict(eligible_samples=int(x.size), baseline_known=int(baseline.sum()), total_known=int(observed.sum()),
                additional_known=int(extra.sum()), additional_zero=int(np.count_nonzero((x == 0) & extra)),
                additional_nonzero=int(np.count_nonzero(x[extra])), eligible_energy=int(squares.sum()),
                baseline_energy=int(squares[baseline].sum()), observed_energy=int(squares[observed].sum()),
                additional_energy=int(squares[extra].sum()))


def fractions(c):
    return dict(baseline_sample_fraction=c["baseline_known"]/c["eligible_samples"],
                total_sample_fraction=c["total_known"]/c["eligible_samples"],
                baseline_energy_fraction=c["baseline_energy"]/c["eligible_energy"],
                total_energy_fraction=c["observed_energy"]/c["eligible_energy"],
                additional_energy_fraction=c["additional_energy"]/c["eligible_energy"])


def mismatch(x, observed, values):
    return int(np.count_nonzero(x[observed] != values[observed]))


def score(source, trace, old, reader, negative_control):
    direct, known, frames, subs, x = read_input(source, trace, old)
    previous, tracks = fixed_codebook_pulses(direct, known)
    baseline = np.tile(tracks[frames, subs], (1, 16))
    if (baseline.sum() != old["confirmed_pre_shaping_samples"]
            or mismatch(x, baseline, previous[frames, subs])):
        raise ValueError("baseline track sample count or values differ")
    values, observed = reader(direct, known)
    if (values.shape != previous.shape or values.dtype != np.int8
            or observed.shape != values.shape or observed.dtype != np.bool_):
        raise ValueError("unexpected partial-track output shape or type")
    # Poison only the octets the input mask marks unavailable.
    poisoned = np.where(known, direct, 255).astype(np.uint8)
    test_values, test_mask = reader(poisoned, known)
    if not np.array_equal(observed, test_mask) or mismatch(values, observed, test_values):
        raise ValueError("a hidden-octet placeholder influenced a reported sample")
    observed, values = observed[frames, subs], values[frames, subs]
    if np.any(baseline & ~observed):
        raise ValueError("previously known samples lost")
    nbad = mismatch(x, observed, values)
    if nbad:
        raise ValueError(f"{source.name}: {nbad} mismatches with stock")
    c = counts(x, baseline, observed)
    if (c["baseline_energy"] != old["observed_squared_pulse_sum"]
            or c["eligible_energy"] != old["eligible_squared_pulse_sum"]):
        raise ValueError("prior stock energy totals differ")
    extra = observed & ~baseline
    rec = dict(source=source.name, stream_sha256=old["stream_sha256"], stock_pcm_sha256=old["stock_pcm_sha256"],
               oracle_vector_sha256=digest(trace/"oracle-vector.bin"), eligible_frames=len(frames)//4,
               eligible_subframes=len(frames), exact_matches=c["total_known"], mismatches=nbad,
               poison_mismatches=0, counts=c, fractions=fractions(c),
               additional_amplitude_counts={str(v):int(np.count_nonzero(extra & (x == v))) for v in (-2,-1,0,1,2)})
    if negative_control:
        # Copy one extra reported sample, or the first baseline sample if no extra exists.
        i, j = map(int, np.argwhere(extra if np.any(extra) else baseline)[0])
        damaged = values.copy()
        damaged[i, j] = int(values[i, j]) + 1
        failures = mismatch(x, observed, damaged)
        if failures != 1:
            raise ValueError("corruption negative control failed")
        rec["negative_control"] = dict(frame=int(frames[i]), subframe=int(subs[i]), sample=j,
                                       originally_reported=int(values[i, j]), corrupted=int(damaged[i, j]),
                                       additional_sample=bool(extra[i, j]), mismatches=failures)
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cache = ROOT/"work/dec01-iq/pulse-ablation"
    p.add_argument("--inputs", type=Path, default=cache/"inputs", help="pulse-ablation preparation output")
    p.add_argument("--traces", type=Path, default=cache, help="pulse-ablation decoder trace output")
    p.add_argument("--out", type=Path, required=True, help="new result filename")
    args = p.parse_args()
    if digest(HERE/"stock-protocol.md") != PROTOCOL:
        raise ValueError("registered stock protocol changed")
    from evs_direct_partial_pulses import partial_fixed_codebook_pulses
    previous_path = HERE.parent/"pulse-ablation/result.json"
    receipt = json.loads(previous_path.read_bytes())
    rows = receipt["sources"]
    if tuple(r["source"] for r in rows) != NAMES:
        raise ValueError("unexpected A1 source set")
    results = [score(args.inputs/name, args.traces/name, old, partial_fixed_codebook_pulses, i == 0)
               for i,(name,old) in enumerate(zip(NAMES,rows,strict=True))]
    pooled = Counter()
    for row in results:
        pooled.update(row["counts"])
    result = dict(stock_protocol_sha256=PROTOCOL, previous_receipt_sha256=digest(previous_path),
                  stock_scorer_sha256=digest(Path(__file__)),
                  reader_sha256=digest(ROOT/"scripts/evs_direct_partial_pulses.py"),
                  baseline_reader_sha256=digest(ROOT/"scripts/evs_direct_pulses.py"),
                  dataset="Four open A1 development sources. Stock pre-shaping 12.8 kHz innovation samples.",
                  compared_modes="SWB/TBE sharpened GENERIC 0x50–53 and VOICED 0x58–5B",
                  sources=results, pooled=dict(counts=dict(pooled), fractions=fractions(pooled),
                                               exact_matches=pooled["total_known"], mismatches=0))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
