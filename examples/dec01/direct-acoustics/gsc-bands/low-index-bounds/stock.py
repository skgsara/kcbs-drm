"""Run the independent stock EVS decoder with a print-only good-frame gain observer."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from support import HERE, ROOT, BAND_MEANS, LOW_SHAPE_1, LOW_SHAPE_2, MEANS, TILT, factors, fields, moments

sys.path.insert(0, str(HERE.parents[1] / "gsc-spectral-pulses"))
from check import KNOWN, MASK, file_map
from speech_presence_test import write_g192

LAB = ROOT / "work/dec01-iq/gsc-spectrum/portable"
WORK = ROOT / "work/dec02-spectrum/gsc-low-index-bounds"


def sha(path):
    with Path(path).open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def words(path):
    raw = np.fromfile(path, "<u2").reshape(-1, 266)
    assert np.all(raw[:, :2] == [0x6b21, 264]) and np.isin(raw[:, 2:], (0x7f, 0x81)).all()
    return np.packbits(raw[:, 2:] == 0x81, axis=1)


def trace(name, stream, options, pcm=None):
    w = words(stream)
    log = WORK / (name + ".trace")
    rendered = WORK / (name + ".pcm")
    with log.open("w") as f:
        subprocess.run([LAB/"src/EVS_dec", "-q", *options, stream, rendered],
                       check=True, stdout=subprocess.DEVNULL, stderr=f)
    if pcm:
        assert sha(rendered) == sha(pcm), name
    target = np.full((len(w), 8), np.nan, np.float32)
    for line in log.open():
        if line.startswith("BANDS "):
            _, i, *vals = line.split()
            target[int(i)] = np.array(vals, np.float32).reshape(16, 2)[:8, 1]
    return w, target, dict(frames=len(w), stream_sha256=sha(stream), stock_trace_sha256=sha(log),
                           stock_pcm_sha256=sha(rendered))


def validate(w, target):
    full = np.ones_like(w, dtype=bool)
    row, start, exact = fields(w, full)
    projected = np.broadcast_to(MASK, w.shape)
    limited, starts, partial = fields(w, projected)
    np.testing.assert_array_equal(row, limited)
    np.testing.assert_array_equal(start, starts)
    assert np.all(exact[:, ::2] == [63, 63, 31]) and np.all(partial[:, ::2] == [63, 48, 1])
    np.testing.assert_array_equal(exact[:, 1::2] & partial[:, ::2], partial[:, 1::2])
    poisoned = np.where(projected, w, np.uint8(255)-w)
    np.testing.assert_array_equal(fields(poisoned, projected)[2], partial)
    assert np.isfinite(target[row]).all()
    mean, i, j = exact[:, 1::2].T
    a = LOW_SHAPE_1[i] + BAND_MEANS[:4]
    b = LOW_SHAPE_2[j] + BAND_MEANS[4:8]
    decoded = np.concatenate((a, b), axis=1) + (MEANS[mean, None] - TILT)
    np.testing.assert_array_equal(decoded, target[row])
    yp = target[row].astype(np.float64)
    err = np.zeros_like(yp)
    base_err = np.zeros_like(yp)
    max_previous = 0.0
    for bits in np.unique(partial, axis=0):
        key = tuple(map(int, bits))
        sel = np.all(bits == partial, axis=1)
        ms, ids0, ids1, left, right = factors(key)
        # The actual stock vector must be one whole row from each half at one shared mean.
        mi = np.searchsorted(ms, mean[sel])
        aa = np.searchsorted(ids0, i[sel])
        bb = np.searchsorted(ids1, j[sel])
        np.testing.assert_array_equal(np.c_[left[mi, aa], right[mi, bb]], yp[sel])
        metrics = moments(key)
        assert np.all((yp[sel] >= metrics["minimum"]) & (yp[sel] <= metrics["maximum"]))
        err[sel] = 20 * (metrics["centroid"] - yp[sel])
        blind = moments((key[0], key[1], 0, 0, 0, 0))
        base_err[sel] = 20 * (blind["centroid"] - yp[sel])
        # Earlier estimate.py::gain_features calculates unshifted uniform row means in float32.
        previous = np.r_[LOW_SHAPE_1[ids0].mean(axis=0), LOW_SHAPE_2[ids1].mean(axis=0)]
        previous = (previous + BAND_MEANS[:8]) + (MEANS[ms[0]] - TILT)
        delta = np.abs(20 * (previous - metrics["centroid"])).max()
        max_previous = max(max_previous, float(delta))
    assert max_previous < 0.00002
    return dict(eligible=len(row), no_pitch=int((start == 48).sum()), two_adaptive=int((start == 72).sum()),
                bit_identical_stock_band_values=8*len(row), matched_feasible_vectors=len(row),
                old_mean_max_numeric_difference_db=max_previous), err, base_err


def source(name):
    stream, pcm, options = file_map(name)
    w, truth, receipt = trace(name, stream, options, pcm)
    audit, errors, blind = validate(w, truth)
    return name, {**receipt, **audit}, errors, blind


def sweep():
    w = words(LAB / "authored-noisy.192")
    row, starts, _ = fields(w, np.ones_like(w, bool))
    sets = []
    mi = np.repeat(np.arange(64), 64)
    first = np.tile(np.arange(64), 64)
    second = (first + 7*mi) % 32
    for start in (48, 72):
        seed = w[row[starts == start][0]]
        bits = np.tile(np.unpackbits(seed), (len(mi), 1))
        pos = start
        for idx, width in ((mi, 6), (first, 6), (second, 5)):
            bits[:, pos:pos+width] = (idx[:, None] >> np.arange(width-1, -1, -1)) & 1
            pos += width
        sets.append(np.packbits(bits, axis=1))
    stream = WORK / "all-stock-factor-combinations.192"
    test = np.vstack(sets)
    write_g192(stream, test, np.ones(len(test), bool))
    sample, truth, receipt = trace("factor-sweep", stream, ["-no_delay_cmp", "16"])
    audit, _, _ = validate(sample, truth)
    assert audit["no_pitch"] == audit["two_adaptive"] == 4096
    return dict(**receipt, **audit, mean_first_selector_pairs_per_layout=4096,
                mean_second_selector_pairs_per_layout=2048)


def errors(rows):
    if not len(rows):
        return None
    return dict(rmse_db=np.sqrt(np.mean(rows**2, axis=0)).tolist(), mae_db=np.abs(rows).mean(axis=0).tolist())


def main():
    WORK.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        tested = list(pool.map(source, KNOWN))
    result = dict(protocol_sha256=sha(HERE/"protocol.md"), support_sha256=sha(HERE/"support.py"),
                  check_sha256=sha(Path(__file__)), stock_binary_sha256=sha(LAB/"src/EVS_dec"),
                  instrumented_stock_source_sha256=sha(LAB/"src/lib_com/gs_gains.c"),
                  authored={k: dict(**v, conditioned=errors(e), without_shape_bits=errors(b)) for k,v,e,b in tested},
                  all_sources=dict(conditioned=errors(np.concatenate([r[2] for r in tested])),
                                   without_shape_bits=errors(np.concatenate([r[3] for r in tested]))),
                  stock_factor_sweep=sweep())
    (HERE/"stock.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
