"""Compare partial-word sound derived from authored IQ with intact stock audio."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from predict import carriers, predict
from score import metrics
from gaps import ROOT, digest, projection, read, save

WORK = ROOT / "work/dec02-spectrum"
OUT = WORK / "partial-stock-controls"
DATA = {"kss": "kss-readback-labelled", "fleurs": "korean-readback/bandwidth-control"}
INPUTS = ROOT / "examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator/forecasts.json"
PROTOCOL = "e2a03a3f2cb51fc272fa6ab8e5c8636b401a2bd8e17978b8f933ce88bd41c1bb"


def checked(path, pin):
    assert digest(path) == pin, path
    return path


def subset(ix, maximum):
    return ix if len(ix) <= maximum else ix[np.linspace(0, len(ix) - 1, maximum).astype(int)]


def inputs(name):
    spec = read(INPUTS)["files"][name]
    src = {k: checked(ROOT / spec[k]["path"], spec[k]["sha256"]) for k in ("baseline", "direct")}
    with np.load(src["direct"], allow_pickle=False) as z:
        coords = (20 * z["ticks"][:, None] + np.arange(20)).ravel()
        w = z["direct_octets"].reshape(-1, 33)
        m = z["direct_octet_mask"].reshape(-1, 33)
    pcm, sr = sf.read(src["baseline"], dtype="int16")
    first = spec["first"]
    take = (coords >= first) & (coords < first + len(pcm)//640)
    assert sr == 32000 and np.array_equal(coords[take], first + np.arange(len(pcm)//640))
    return w[take], m[take].sum(1) == 22, pcm.reshape(-1,640)


def model(words, ids, wave, mask, example):
    ids = subset(ids, 1024)
    if len(ids) < 32:
        return np.zeros((321, 3), dtype=complex)
    train = carriers(np.where(mask, words[ids], 0), np.broadcast_to(mask, (len(ids), 33)))
    h = []
    for i in range(3):
        impulse = np.zeros((640, 3))
        impulse[0, i] = 1
        h.append(np.fft.rfft(predict(train, impulse, wave[ids].astype(float))))
    h = np.stack(h, axis=1)
    expected = predict(train, example, wave[ids].astype(float))
    actual = np.fft.irfft((np.fft.rfft(example, axis=0) * h).sum(1))
    np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-7)
    return h


def geometry():
    projections = HERE.parents[1] / "edogawa"
    predictions = HERE.parent / "edogawa"
    fields = checked(projections / "fields.npz", read(projections / "receipt.json")["fields"])
    signed = checked(predictions / "signed.npz", read(predictions / "seal.json")["signed_sha256"])
    with np.load(fields, allow_pickle=False) as q, np.load(signed, allow_pickle=False) as s:
        active = s["input_fields"]
        groups = q["native_words"][active] // 60
        types = q["direct_octets"][active, 0] & 252
        layouts = [tuple(np.flatnonzero(m).tolist()) for m in q["direct_columns"][active]]
    patterns = Counter(zip(types.tolist(), layouts))
    assert len(patterns) == 5 and sum(patterns.values()) == 8
    return patterns, groups


def forecast():
    checked(HERE / "protocol.md", PROTOCOL)
    ed = WORK / "fade-recovery/delivered/edogawa"
    doc, _, coords, broadcast, edm = projection(ed)
    row, = doc["speech"]["files"]
    peer_wave, sr = sf.read(checked(ed / row["file"], row["sha256"]), dtype="int16")
    assert sr == 32000
    native = row["first_native_tick"] * 20 + row["first_slot"]
    earlier = (coords >= native) & (coords < native + len(peer_wave)//640)
    broadcast, edm, coords = broadcast[earlier], edm[earlier], coords[earlier]
    peer_wave = peer_wave.reshape(-1,640)[coords-native]
    patterns, groups = geometry()
    arrays, ledger = {}, {}
    OUT.mkdir(exist_ok=True)
    for name in DATA:
        words, full, wave = inputs(name)
        ids = np.arange(len(wave))
        fam = words[:,0] & 252
        tracks = {k: [] for k in ("indices", "partial", "transfer", "features", "mode", "geometry")}
        details = []
        for mode in sorted({m for m, _ in patterns}):
            cycle = [layout for (m,layout), count in patterns.items() if m == mode for _ in range(count)]
            possible = np.flatnonzero((ids > len(ids)//2 + 60) & (ids < len(ids)-1) & full & (fam == mode))
            for number, layout in enumerate(dict.fromkeys(cycle)):
                selected = [i for i, item in enumerate(cycle) if item == layout]
                target = subset(possible[np.isin(np.arange(len(possible)) % len(cycle), selected)], 256)
                if not len(target):
                    continue
                mask = np.zeros(33, bool)
                mask[list(layout)] = True
                zeroed = np.where(mask, words[target], 0)
                obs = carriers(zeroed, np.broadcast_to(mask, zeroed.shape))
                active = np.any(obs != 0, axis=(1,2))
                example = obs[np.flatnonzero(active)[0]] if active.any() else obs[0]
                training = np.flatnonzero((ids < len(ids)//2 - 60) & full & (fam == mode))
                ed_ids = np.flatnonzero((edm.sum(1) == 22) & ((broadcast[:,0]&252) == mode) & ~np.isin(coords//60, groups))
                spectrum = np.fft.rfft(obs, axis=1)
                for arm, w, selected_ids, y in [("partial", words, training, wave), ("transfer", broadcast, ed_ids, peer_wave)]:
                    h = model(w, selected_ids, y, mask, example)
                    estimated = np.rint(np.fft.irfft((spectrum * h[None,:,:]).sum(2), axis=1))
                    assert np.max(abs(estimated)) < 32767 and not estimated[~active].any()
                    tracks[arm].append(estimated.astype("<i2"))
                tracks["indices"].append(target)
                tracks["features"].append(active)
                tracks["mode"].append(np.full(len(target), mode, np.uint8))
                tracks["geometry"].append(np.full(len(target), number, np.uint8))
                details.append(dict(mode=int(mode), columns=list(layout), same_programme_donors=min(1024,len(training)),
                                    edogawa_donors=min(1024,len(ed_ids)), held=len(target), active=int(active.sum())))
        store = {k:np.concatenate(v) for k,v in tracks.items()}
        order = np.argsort(store["indices"])
        assert len(np.unique(store["indices"])) == len(order)
        arrays.update({name+"_"+k: v[order] for k,v in store.items()})
        ledger[name] = dict(geometry=details, registry=read(INPUTS)["files"][name]["direct"]["sha256"])
    dest = OUT / "forecasts.npz"
    np.savez_compressed(dest, **arrays)
    save(HERE / "seal.json", dict(code=digest(Path(__file__)), protocol=PROTOCOL,
        fitter=digest(HERE.parent / "predict.py"), edogawa=doc["iq_sha256"], edogawa_speech=row["sha256"],
        forecasts=digest(dest), cohorts=ledger))


def score():
    seal = read(HERE / "seal.json")
    assert seal["code"] == digest(Path(__file__))
    cases = {}
    with np.load(checked(OUT / "forecasts.npz", seal["forecasts"]), allow_pickle=False) as z:
        for name, location in DATA.items():
            folder = WORK / location
            frozen = read(folder / "frozen.json")
            rec = frozen["files"]["stock"]
            stock, sr = sf.read(checked(folder / rec["path"], rec["sha256"]), dtype="int16")
            assert sr == 32000 and len(stock) == frozen["samples"]
            stock = stock.reshape(-1,640)
            ids = z[name+"_indices"]
            active = z[name+"_features"]
            result = {}
            for arm in ("partial", "transfer"):
                x = z[name+"_"+arm].astype(float)
                result[arm] = {}
                for delta in [0,-1,1]:
                    truth = stock[ids+delta].astype(float)
                    result[arm][str(delta)] = dict(all_words=metrics(x,truth), active=metrics(x[active],truth[active]))
                mse = [result[arm][str(d)]["active"]["squared_error_over_silence"] for d in (0,-1,1)]
                result[arm]["passes"] = bool(active.sum()>=32 and mse[0]<=.95 and mse[0]<min(mse[1:]))
            cases[name] = dict(iq=frozen["iq_sha256"], stock=rec["sha256"], cases=result)
    save(HERE / "results.json", dict(seal=digest(HERE / "seal.json"), results=cases))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("forecast", "score"))
    args = p.parse_args()
    forecast() if args.stage == "forecast" else score()
