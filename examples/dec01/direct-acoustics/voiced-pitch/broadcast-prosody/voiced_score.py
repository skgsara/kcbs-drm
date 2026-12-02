"""Measure periodic speech resynthesis on fixed native words, reference speech and AM."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from pystoi import stoi
from scipy.io import wavfile
from scipy.signal import resample_poly

from evaluate import frequencies
from forecast import AC, FIELD, HERE, PANELS, ROOT, WORK, checked, read, save, sha
from voiced import PIN, frequencies_from_words


def word_pitch(wave, indices):
    at_12800 = resample_poly(wave.astype(float), 2, 5)
    centers = 256*indices + 224
    good = (centers >= 256) & (centers+256 <= len(at_12800))
    out = np.full(len(indices),np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(at_12800,512)
    out[good] = frequencies(windows[centers[good]-256])
    return out


def accuracy(data, ref):
    eligible = np.isfinite(ref)
    result = {}
    for k, hz in data.items():
        diff = 1200*np.abs(np.log2(hz[eligible]/ref[eligible]))
        result[k] = dict(hits=int((diff<=100).sum()), denominator=int(eligible.sum()),
                         measurable=int(np.isfinite(diff).sum()))
    return result


def estoi(reference, signal):
    np.random.seed(20261202)
    return float(stoi(reference.astype(float), signal.astype(float), 32000, extended=True))


def main():
    checked(HERE/"voiced-playback.md", PIN)
    frozen = read(WORK/"voiced-seal.json")
    if frozen["protocol"] != PIN:
        raise ValueError("Different frozen treatment")
    h = read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    previous = read(WORK/"result.json")
    measure = checked(WORK/"measurements.npz", previous["measurements"])
    cohort = read(AC/"waveform-speech-objective/level-calibration/fresh-eight.json")
    decoder = checked(ROOT/"work/evs_gcc_independent/EVS_dec",cohort["decoder_sha256"])
    radio, studio = {}, {}
    with TemporaryDirectory(dir=WORK) as temp:
        for name, item in frozen["files"].items():
            base = checked(ROOT/h[name]["candidate"]["path"],item["source"])
            waves = {"baseline":wavfile.read(base)[1]}
            for arm, meta in item["arms"].items():
                waves[arm] = wavfile.read(checked(WORK/f"{name}-voiced-{arm}.wav",meta["sha256"]))[1]
            if name == "nov28":
                with np.load(WORK/"pitch.npz") as z:
                    hz=z["hz"]
                info = read(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json")
                am, fs = sf.read(checked(FIELD/"simulcast-validation/comparison/6100.wav",info["am_sha256"]))
                if fs!=12000: raise ValueError("Unexpected AM clock")
                all_pos = np.flatnonzero(np.isfinite(hz))
                derived = {}
                for arm, x in waves.items():
                    f = np.full(len(hz),np.nan)
                    f[all_pos] = word_pitch(x, all_pos)
                    derived[arm] = f
                with np.load(measure) as archived:
                    for a,b in PANELS:
                        k=f"{a}-{b}"
                        idx = np.flatnonzero(np.isfinite(hz[50*a:50*b]))
                        ref=archived[k+"_reference"][idx]
                        scores=accuracy({arm:f[50*a:50*b][idx] for arm,f in derived.items()}, ref)
                        n=(b-a)*32000
                        pos=a*12000-63120-326*15/16+np.arange(n)*3/8
                        lo, hi = int(np.floor(pos[0])), int(np.ceil(pos[-1]))+1
                        am_window = np.interp(pos,np.arange(lo,hi),am[lo:hi])
                        quality={arm:estoi(am_window,v[a*32000:b*32000]) for arm,v in waves.items()}
                        radio[k]=dict(seconds=b-a,pitch=scores,estoi=quality)
            else:
                src=next(r for r in cohort["sources"] if r["source"]==name)
                stock_path=Path(temp)/(name+".pcm")
                stream=checked(FIELD/"speaker-diversity/holdouts"/name/"speech.192",src["reference_stream_sha256"])
                subprocess.run([decoder,"-q","32",stream,stock_path],check=True,capture_output=True)
                stock=np.fromfile(checked(stock_path,src["reference_pcm_s16le_sha256"]),"<i2")
                _,hz=frequencies_from_words(FIELD/"speaker-diversity/holdouts"/name/"projected.npz")
                idx=np.flatnonzero(np.isfinite(hz))
                ref=word_pitch(stock,idx)
                studio[name]=dict(pitch=accuracy({arm:word_pitch(v,idx) for arm,v in waves.items()}, ref),
                                  estoi={arm:estoi(stock,v) for arm,v in waves.items()})
    primary=["57-76","95-114"]
    transfer=["6-12","38-51","54-57","76-95"]
    def gain(row):
        return row["estoi"]["received"]-row["estoi"]["baseline"]
    relevant=[radio[k]["pitch"] for k in [*primary,"38-51","76-95"]]
    gates=dict(pitch_transfer=all(v["received"]["hits"]-v["baseline"]["hits"] >= .10*v["received"]["denominator"]
                                 and v["received"]["hits"]>v["rotated"]["hits"] for v in relevant),
               primary_floor=all(gain(radio[k])>-.003 for k in primary),
               secondary_weighted=sum(gain(radio[k])*radio[k]["seconds"] for k in transfer)>0,
               no_clipping=all(v["arms"]["received"]["limit_exceedances"]==0 for v in frozen["files"].values()),
               primary_gain=min(gain(radio[k]) for k in primary)>0 and np.mean([gain(radio[k]) for k in primary])>=.005,
               stock_median=np.median([gain(v) for v in studio.values()])>0)
    save(WORK/"voiced-results.json",dict(protocol=PIN,forecasts=sha(WORK/"voiced-seal.json"),scorer=sha(Path(__file__)),
         studio=studio,radio=radio,gates={k:bool(v) for k,v in gates.items()}))


if __name__=="__main__":
    main()
