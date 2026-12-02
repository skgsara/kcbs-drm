"""Compare directly observed EVS parameters on disjoint source intervals."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import correlate, resample_poly

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").exists())
FIELD = ROOT / "work/dec02-spectrum"
AM = FIELD / "simulcast-validation"
ARTICLE = FIELD / "public-reference-access/nov15-news/KCBS_1100UTC_STREAM.mp3"
ENCODERS = FIELD / "korean-readback/bandwidth-control"
MISMATCHES = {
    "unrelated_korean_speech": ROOT / "work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01/encoder-input.pcm",
    "unrelated_music": FIELD / "music-donor-spectrum/calibration/controls/input.pcm",
}
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_subframe_pitch import subframe_pitch
from evs_direct_tbe import superhighband_gains
from evs_direct_tcx import tcx_envelope_fields
from receiver_acelp_layout import core_field_words


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def floats(values, mask):
    return np.where(mask, values, np.nan).astype(np.float64)


def features(words, known):
    valid = known[:, 0]
    mode = words[:, 0]
    core = core_field_words(words, known)
    _, energy = scaled_innovation_energy(core, known)
    _, _, _, shb = superhighband_gains(words, known)
    _, _, pitch = subframe_pitch(core, known)
    num = np.isfinite(pitch).sum(axis=1)
    pitch_hz = np.nansum(pitch, axis=1) / np.maximum(1, num)
    pitch_hz[num == 0] = np.nan
    gain = np.full(len(mode), np.nan)
    for j in np.flatnonzero((mode >= 0xfc) & valid):
        record = tcx_envelope_fields(words[j], known[j])
        if "gain_index_low" in record:
            gain[j] = (record["gain_index_high"] + record["gain_index_low"]) / 2
    names = {"generic": np.isin(mode & 0xfc, (0x50, 0x98)), "voiced": (mode & 0xfc) == 0x58,
             "tcx": mode >= 0xfc, "hq": (mode & 0xfc) == 0xf8,
             "transition": (mode & 0xfc) == 0x60, "inactive": (mode >> 3) == 14}
    measures = {("mode", k): floats(v, valid) for k, v in names.items()}
    measures.update({("innovation", "db"): energy, ("shb", "log_frame_gain"): np.log10(shb),
                     ("pitch", "log_hz"): np.log2(pitch_hz), ("tcx", "gain_bound_midpoint"): gain})
    smooth = {}
    for label, values in measures.items():
        keep = np.isfinite(values).astype(np.float64)
        density = uniform_filter1d(keep, 10, mode="constant")
        value = uniform_filter1d(np.nan_to_num(values).astype(np.float64), 10, mode="constant")
        smooth[label] = floats(value / np.maximum(.01, density), valid & (density >= .29))
    return smooth, valid


def native(path):
    with np.load(path, allow_pickle=False) as z:
        ticks = z["ticks"]
        coords = ((ticks - ticks[0])[:, None] * 20 + np.arange(20)).ravel()
        words = np.zeros((coords[-1]+1, 33), np.uint8)
        mask = np.zeros(words.shape, dtype=bool)
        words[coords] = z["direct_octets"].reshape(-1, 33)
        mask[coords] = z["direct_octet_mask"].reshape(-1, 33)
    assert not mask[:, 1::3].any()
    return features(words, mask), dict(file=str(path.relative_to(ROOT)), sha256=digest(path),
        first_native_word=int(ticks[0])*20, timeline_frames=len(words), received_mode_frames=int(mask[:, 0].sum()))


def normalized(data):
    data = np.asarray(data, dtype=np.float64)
    rms = np.sqrt(np.mean(data ** 2))
    gain = min(.1 / rms, .95 / np.max(np.abs(data)))
    return np.rint(32768 * gain * data).astype("<i2")


def encode(folder, data, encoder):
    pcm = folder / "in.pcm"
    data.tofile(pcm)
    out = folder / "out.192"
    subprocess.run([str(encoder), "-q", "-max_band", "SWB", "13200", "32", str(pcm), str(out)],
                   capture_output=True, check=True)
    g = np.fromfile(out, "<u2").reshape(-1, 266)
    assert (g[:, :2] == (0x6b21, 264)).all() and np.isin(g[:, 2:], (0x7f, 0x81)).all()
    words = np.packbits(g[:, 2:] == 0x81, axis=1)
    mask = np.broadcast_to(np.arange(33)%3 != 1, words.shape)
    # Remove all 11 uncarried octets before any call to a field reader.
    words = np.where(mask, words, 0).astype(np.uint8)
    return features(words, mask), dict(frames=len(g), pcm_sha256=digest(pcm), g192_sha256=digest(out),
        encoder_sha256=digest(encoder), observed_header_histogram={f"{k:02x}": int(n)
        for k,n in zip(*np.unique(words[:, 0], return_counts=True), strict=True)})


def xcorr(a, b):
    return correlate(a, b, mode="full", method="fft")


def paired(x, y, query_mask):
    good_x = np.isfinite(x).astype(float)
    good_y = (np.isfinite(y) & query_mask).astype(float)
    a = np.nan_to_num(x)
    b = np.nan_to_num(y)*good_y
    n = np.rint(xcorr(good_x, good_y)).clip(min=0).astype(int)
    total = np.maximum(1, n)
    sx, sy = xcorr(a, good_y), xcorr(good_x, b)
    vx = np.maximum(0, xcorr(a*a, good_y) - sx*sx / total)
    vy = np.maximum(0, xcorr(good_x, b*b) - sy*sy / total)
    denom = np.sqrt(vx*vy)
    value = (xcorr(a, b) - sx*sy / total) / np.maximum(1e-10, denom)
    # Constant categories can develop FFT roundoff noise at long offsets.
    ok = (n >= 80) & (vx > 1e-6) & (vy > 1e-6)
    return floats(np.clip(value, -1, 1), ok), n


def curves(target, query, part):
    signals, target_valid = target
    q_signals, q_valid = query
    overlaps = np.rint(xcorr(target_valid.astype(float), (q_valid & part).astype(float))).astype(int)
    offsets = np.arange(-len(q_valid)+1, len(target_valid))
    groups = {}
    counts = {}
    for key, x in signals.items():
        family = key[0]
        y, n = paired(x, q_signals[key], part)
        groups.setdefault(family, []).append(y)
        counts.setdefault(family, []).append(n)
    family_curves = {}
    for label, data in groups.items():
        rows = np.array(data)
        n = np.isfinite(rows).sum(axis=0)
        family_curves[label] = floats(np.nansum(rows,axis=0)/np.maximum(1,n), n>0)
    table = np.array(list(family_curves.values()))
    families = np.isfinite(table).sum(axis=0)
    scores = floats(np.nansum(table,axis=0)/np.maximum(1,families), (families>=2)&(overlaps>=500))
    return offsets, scores, family_curves, counts, overlaps


def first_max(values):
    indices = np.flatnonzero(np.isfinite(values))
    return int(indices[np.argmax(values[indices])]) if len(indices) else None


def frame_point(index, info):
    offsets, score, families, counts, overlap = info
    if index is None or not 0 <= index < len(score) or not np.isfinite(score[index]):
        return None
    return dict(offset_frames=int(offsets[index]), offset_seconds=float(offsets[index]/50),
        score=float(score[index]), overlap_mode_frames=int(overlap[index]),
        family_scores={k:float(v[index]) for k,v in families.items() if np.isfinite(v[index])},
        paired_feature_counts={k:[int(z[index]) for z in rows] for k,rows in counts.items()})


def evaluate(target, query, calibration=False):
    t = np.arange(len(query[1]))/50
    masks = ((t>=2)&(t<20), (t>=40)&(t<58)) if calibration else ((t//6)%2==0, (t//6)%2==1)
    # Permit a score only when the entire smoothing window belongs to this split.
    masks = [minimum_filter1d(mask.astype(np.uint8), 11, mode="constant") > 0 for mask in masks]
    train, hold = (curves(target,query,split) for split in masks)
    train_idx, hold_idx = first_max(train[1]), first_max(hold[1])
    row = dict(discovery=frame_point(train_idx,train), confirmation_optimum=frame_point(hold_idx,hold),
               discovery_placements=int(np.isfinite(train[1]).sum()), confirmation_placements=int(np.isfinite(hold[1]).sum()))
    if train_idx is None:
        return row
    offset = int(train[0][train_idx])
    j = np.arange(max(0, -offset), min(len(query[1]), len(target[1])-offset))
    for key, target_measure in target[0].items():
        x, y = target_measure[j+offset], query[0][key][j]
        for mask in masks:
            ok = mask[j] & np.isfinite(x) & np.isfinite(y)
            if ok.sum() < 80 or min(x[ok].var(), y[ok].var())*ok.sum() <= 1e-6:
                continue
            # Check the FFT implementation against explicit pairing on the selected clock.
            measured = np.corrcoef(x[ok],y[ok])[0,1]
            fast, _ = paired(target_measure,query[0][key],mask)
            np.testing.assert_allclose(fast[train_idx],measured,atol=2e-7)
    wrong = floats(hold[1], np.abs(hold[0]-train[0][train_idx])>100)
    row.update(confirmation_at_discovery=frame_point(train_idx,hold),
        best_wrong_confirmation=frame_point(first_max(wrong),hold),
        shifted_confirmation={str(d):frame_point(train_idx+50*d,hold) for d in (-5,-2,2,5)})
    if calibration:
        known = int(np.argmin(np.abs(hold[0]/50-55.28546875)))
        row.update(published_clock_seconds=55.28546875, known_clock_discovery=frame_point(known,train),
                   known_clock_confirmation=frame_point(known,hold))
    return row


def reverse(query):
    return {k:y[::-1] for k,y in query[0].items()}, query[1][::-1]


def main():
    am_path=AM/"sideband-reference/reference.npy"
    assert digest(am_path) == "2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d"
    assert digest(ARTICLE) == "0ffa880723b59caa49154f4c604416c481501ce89eb544b6d0d896a5f9f9dca4"
    am = np.load(am_path, mmap_mode="r")
    reference_pcm = normalized(resample_poly(am[50*12000:110*12000], 8, 3))
    audio = subprocess.check_output(["ffmpeg","-nostdin","-loglevel","error","-i",str(ARTICLE),
                    "-f","f32le","-ar","32000","-ac","1","pipe:1"])
    article = normalized(np.frombuffer(audio, "<f4"))
    originals = {"nov28_calibration": reference_pcm, "article": article}
    for name,path in MISMATCHES.items():
        data = np.memmap(path, "<i2", "r")[:len(article)]
        originals[name] = normalized(data)
    control, cmeta = native(AM/"receiver/transport/direct-slots.npz")
    broadcast, bmeta = native(FIELD/"narrow-runtime/original-3205/radio/diversity/transport/direct-slots.npz")
    result = dict(protocol_sha256=digest(HERE/"protocol.md"), code_sha256=digest(Path(__file__)),
        projections={"nov28":cmeta,"original":bmeta},
        source_sha256={name:digest(path) for name,path in {"article":ARTICLE,"nov28_calibration":am_path,**MISMATCHES}.items()},
        trials={})
    with TemporaryDirectory() as tmp:
        for encoder_type in ("forced","stock"):
            encoder=ENCODERS/encoder_type/"EVS_cod"
            rows = result["trials"][encoder_type] = {}
            for name,pcm in originals.items():
                query, meta = encode(Path(tmp),pcm,encoder)
                target = control if name=="nov28_calibration" else broadcast
                matched = evaluate(target,query,name=="nov28_calibration")
                reversed_test = evaluate(target,reverse(query),name=="nov28_calibration")
                rows[name] = dict(encoded=meta, ordered=matched, reversed=reversed_test)
                print(encoder_type,name, "discovery", matched["discovery"] and matched["discovery"]["offset_seconds"],
                      "held",matched["confirmation_optimum"] and matched["confirmation_optimum"]["offset_seconds"], flush=True)
    for name, rows in result["trials"].items():
        cal=rows["nov28_calibration"]["ordered"]
        positive=all(cal[k] and abs(cal[k]["offset_seconds"]-55.28546875)<=.30 for k in ("discovery","confirmation_optimum"))
        article_case=rows["article"]["ordered"]
        a,b=article_case["discovery"],article_case["confirmation_optimum"]
        same=bool(a and b and abs(a["offset_seconds"]-b["offset_seconds"])<=.3)
        received=article_case.get("confirmation_at_discovery")
        others=[article_case.get("best_wrong_confirmation"),rows["article"]["reversed"].get("confirmation_optimum")]
        others.extend(rows[k]["ordered"].get("confirmation_optimum") for k in MISMATCHES)
        beats=bool(received and all(other and received["score"]>other["score"] for other in others))
        rows["criterion"]=dict(calibrated=bool(positive),article_splits_agree=same,
                               beats_wrong_and_unmatched=beats,accepted=bool(positive and same and beats))
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
