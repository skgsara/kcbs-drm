"""Apply the unchanged northern adjustments to eight independently received Seoul programmes."""
from pathlib import Path
import json
import subprocess

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from fetch import HERE, WORK
import model
from score import digest, estoi, read

ROOT = HERE.parents[3]
FIELD = ROOT / "work/dec02-spectrum"
PARENT = FIELD / "contextual-speech/waveform-objective/headroom/forecasts.json"
REGISTRY = HERE.parent / "waveform-speech-objective/level-calibration/fresh-eight.json"
DIR = WORK / "seoul"
SPEAKERS = ("s05","s10","s15","s20","s25","s30","s35","s40")


def forecasts():
    assert digest(HERE / "cross-dialect.md") == "d4f97ad302373ea3c9fbf2dfecbce817c650b87164f0e1af28154afb8b8bb801"
    assert digest(PARENT) == "a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce"
    primary = read(WORK / "forecasts.json")
    assert digest(WORK / "weights.npz") == primary["frozen_weights_sha256"]
    with np.load(WORK / "weights.npz", allow_pickle=False) as z:
        m = {k:z[k] for k in z.files}
    old = read(PARENT)["sources"]
    all_files = {}
    for name in SPEAKERS:
        source = FIELD / "speaker-diversity/holdouts" / name
        meta = read(source / "manifest.json")
        f = old[name]["candidate"]
        base = ROOT / f["path"]
        assert digest(base) == f["sha256"]
        rate, wave = wavfile.read(base)
        p = source / "projected.npz"
        assert digest(p) == meta["files"]["projected.npz"]
        with np.load(p, allow_pickle=False) as z:
            words = z["words"]
            assert np.all(np.diff(z["coords"]) == 1) and words.shape == (3000, 33)
        assert rate == 32000 and len(wave) == 1920000
        b = model.split(wave)
        g = model.gains(model.features(words, model.power_db(b)), m)
        shuffled = g.copy()
        rng = np.random.default_rng(26020314)
        for mode in np.unique(words[:, 0]):
            ix = np.flatnonzero(words[:, 0] == mode)
            shuffled[ix] = g[rng.permutation(ix)]
        target = DIR / name
        target.mkdir(exist_ok=False, parents=True)
        files = {}
        for a, pcm in {"baseline":wave, "static":model.apply(wave,b,np.broadcast_to(m["target"],g.shape)),
                       "candidate":model.apply(wave,b,g), "shuffled":model.apply(wave,b,shuffled)}.items():
            out = target / (a + ".wav")
            wavfile.write(out, 32000, pcm)
            files[a] = digest(out)
        all_files[name] = files
    result = dict(sources=all_files, weights_sha256=primary["frozen_weights_sha256"], previous_forecast_sha256=digest(PARENT))
    with (DIR / "forecasts.json").open("x") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


def score():
    seal = read(DIR / "forecasts.json")
    known = {r["source"]:r for r in read(REGISTRY)["sources"]}
    for n, files in seal["sources"].items():
        for a, pin in files.items():
            assert digest(DIR / n / (a + ".wav")) == pin
    results = {}
    prior = read(HERE.parent / "contextual-speech/waveform-objective/headroom/results.json")["groups"]["seoul"]
    for n in SPEAKERS:
        source = FIELD / "speaker-diversity/holdouts" / n
        rec = read(source / "manifest.json")
        coded = source / "speech.192"
        assert digest(coded) == known[n]["reference_stream_sha256"]
        stockfile = DIR / n / "stock.pcm"
        subprocess.run([ROOT / "work/evs_gcc_independent/EVS_dec", "-q", "32", coded, stockfile], check=True, capture_output=True)
        assert digest(stockfile) == known[n]["reference_pcm_s16le_sha256"]
        original = source / "input.pcm"
        assert digest(original) == rec["files"]["input.pcm"]
        r = {}
        for k, path in (("stock",stockfile), ("original",original)):
            truth = np.fromfile(path,"<i2")
            r[k] = {a:estoi(truth,wavfile.read(DIR/n/(a+".wav"))[1],known[n]["estoi_seed"]) for a in model.ARMS}
        assert abs(r["stock"]["baseline"] - prior[n]["candidate"]["estoi"]) < 1e-10
        results[n] = r
    stats = {}
    for ref in ("stock", "original"):
        x = np.array([results[n][ref]["candidate"] - results[n][ref]["baseline"] for n in SPEAKERS])
        rng = np.random.default_rng(26020316)
        sample = np.median(x[rng.integers(0,len(x),size=(10000,len(x)))],axis=1)
        stats[ref] = dict(median_paired_gain=float(np.median(x)), improved_speakers=int((x>0).sum()),
                          median_95_speaker_interval=np.quantile(sample,[.025,.975]).tolist())
    with (DIR / "results.json").open("x") as stream:
        stream.write(json.dumps(dict(speakers=results,summary=stats,forecast_sha256=digest(DIR/"forecasts.json")),
                                indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__ == "__main__":
    with threadpool_limits(1):
        forecasts()
        score()
