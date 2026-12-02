"""Freeze the four-subframe source and its within-word time reversal before evaluation."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, firwin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from forecast import AC, FIELD, ROOT, RX, WORK, checked, read, save, sha
from harmonic import FREQUENCIES, RATE, SCALE, WIDTH, WINDOW, render
from held_mix import known_pitch
from voiced import estimate_trajectory, voiced_pitch_bounds

PIN = "0d85260ef0f8ec93b5dea601f9573eebad5b6b01698020c3abcfebb33705706c"
OUT = WORK / "subframes"


def schedule(name, count):
    first, final, pin = known_pitch(name, count)
    pitch = np.repeat(final[:, None], 4, axis=1)
    if name == "nov28":
        listener = read(RX / "report.json")
        radio = RX / listener["receiver_report"]
        prior = read(WORK / "sealed.json")
        key = "estimated_voiced_pitch"
        path = checked(radio.parent / read(radio)[key]["file"], prior["native_fields"][key])
        with np.load(path) as d:
            at = 20*d["ticks"].astype(np.int64) + d["slots"] - first
            pitch[at] = d["estimated_pitch_hz"]
    else:
        path = (FIELD / "kss-readback-labelled/programme-slots.npz" if name == "kss"
                else FIELD / "korean-readback/bandwidth-control/a/programme-slots.npz")
        with np.load(checked(path, pin)) as z:
            lo, hi, _ = voiced_pitch_bounds(z["direct_octets"].reshape(-1,33), z["direct_octet_mask"].reshape(-1,33))
        at = np.flatnonzero(np.isfinite(lo).all(axis=1))
        pitch[at] = 12800 / estimate_trajectory(at+first, lo[at], hi[at])
    np.testing.assert_allclose(pitch[:,3], final, rtol=1e-7, equal_nan=True)
    if np.any(np.isfinite(pitch).any(axis=1) != np.isfinite(pitch).all(axis=1)):
        raise ValueError("Incomplete four-subframe trajectory")
    return first, pitch


def waveform(x, pitch, first):
    low = fftconvolve(x.astype(float), firwin(257, [80, 4000], pass_zero=False, fs=RATE), mode="same")
    padded = np.pad(x.astype(float), WIDTH//2)
    dry, harmonic = np.zeros_like(low), np.zeros_like(low)
    eligible = np.isfinite(pitch).all(axis=1) & x.reshape(-1,640).any(axis=1)
    runs = np.flatnonzero(np.diff(np.r_[False,eligible,False])).reshape(-1,2)
    ramp = np.sin(np.linspace(0, np.pi/2, 160))**2
    for a,b in runs:
        sample_hz = np.repeat(pitch[a:b].reshape(-1), 160)
        phase_zero = ((int(first+a)*2654435761) % 65536) / 65536
        phase = 2*np.pi*(phase_zero + np.cumsum(np.r_[0,sample_hz[:-1]])/RATE)
        n = len(phase)
        voice, norm = np.zeros(n), np.zeros(n)
        for c in range(0, n+1, 320):
            f0 = sample_hz[min(c,n-1)]
            count = int(4000//f0)
            index = np.rint(FREQUENCIES/f0).astype(int)
            use = (FREQUENCIES >= 80) & (FREQUENCIES <= 4000) & (index >= 1) & (index <= count)
            spectrum = np.fft.rfft(padded[a*640+c:a*640+c+WIDTH]*WINDOW)
            power = np.bincount(index[use], np.abs(spectrum[use])**2, minlength=count+1)[1:]
            coefficient = SCALE*np.sqrt(power)
            order = np.arange(1, count+1)
            coefficient[order*f0 < 80] = 0
            lo, hi = max(0,c-640), min(n,c+640)
            weight = WINDOW[lo-c+640:hi-c+640]
            voice[lo:hi] += weight*(np.sin(phase[lo:hi,None]*order) @ coefficient)
            norm[lo:hi] += weight
        taper = np.ones(n)
        taper[:160], taper[-160:] = ramp, ramp[::-1]
        harmonic[a*640:b*640] = taper*voice/np.maximum(norm,1e-8)
        dry[a*640:b*640] = taper*low[a*640:b*640]
    return render(x, (dry, harmonic), 1.)


def main():
    checked(HERE/"protocol.md",PIN)
    OUT.mkdir(exist_ok=True)
    frozen = read(WORK/"mix-seal.json")
    original = read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    forecasts = {}
    for name, f in frozen["files"].items():
        item = original[name]["candidate"]
        rate, x = wavfile.read(checked(ROOT/item["path"],f["source"]))
        if rate != RATE:
            raise ValueError("Unexpected wave rate")
        first, pitch = schedule(name,len(x)//640)
        path = OUT/f"{name}-schedule.npz"
        np.savez_compressed(path, hz=pitch, first_word=first)
        changing = np.isfinite(pitch).all(axis=1) & np.any(pitch != pitch[:,3:4],axis=1)
        arms = {}
        for arm, values in (("forward",pitch),("reversed",pitch[:,::-1])):
            y, health = waveform(x, values, first)
            if y.reshape(-1,640)[~x.reshape(-1,640).any(axis=1)].any():
                raise ValueError("Changed silent word")
            out = OUT/f"{name}-{arm}.wav"
            wavfile.write(out,rate,y)
            arms[arm] = dict(sha256=sha(out), **health)
        forecasts[name] = dict(protected=f["source"], last_only=f["arms"]["received"]["sha256"], schedule=sha(path),
                               changing_words=int(changing.sum()), arms=arms)
    save(OUT/"seal.json",dict(protocol=PIN, code=sha(Path(__file__)), files=forecasts))


if __name__ == "__main__":
    main()
