"""Drive the existing IQ speech envelope with sparse, received speech pitch."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import firwin, fftconvolve
from scipy.signal.windows import hann

from forecast import AC, FIELD, HERE, RX, ROOT, WORK, checked, read, save, sha

sys.path.insert(0, str(ROOT / "scripts"))
from evs_voiced_pitch_bounds import voiced_pitch_bounds
from evs_pitch_trajectory import estimate_trajectory
from evs_generic_pitch import generic_pitch_pairs

PIN = "a4548ba5b11b5e7d3f330a6a14d4048bde5d28ede12eeca886ea4e63aa84093f"
WIDTH = 1280
HOP = 320
WINDOW = hann(WIDTH, sym=False)
FREQ = np.fft.rfftfreq(WIDTH, 1/32000)
LOW = firwin(257, [80, 2500], pass_zero=False, fs=32000)
AMPLITUDE_SCALE = 2 / np.sqrt(WIDTH * np.sum(WINDOW*WINDOW))


def frequencies_from_words(path):
    with np.load(path, allow_pickle=False) as z:
        words, mask, coords = z["words"], z["observed"], z["coords"]
    low, high, _ = voiced_pitch_bounds(words, mask)
    valid = np.isfinite(low).all(axis=1)
    hz = np.full(len(words), np.nan)
    hz[valid] = 12800 / estimate_trajectory(coords[valid], low[valid], high[valid])[:, 3]
    lags = generic_pitch_pairs(words, mask)
    final = lags[:, :, 1]
    same = np.isfinite(final).all(axis=1) & (final[:, 0] == final[:, 1])
    hz[same] = 12800 / final[same, 0]
    return int(coords[0]), hz


def treatment(wave, hz, origin):
    if wave.shape != (len(hz) * 640,) or wave.dtype != np.int16:
        raise ValueError("Expected a matching 32 kHz native timeline")
    source = wave.astype(float)
    low = fftconvolve(source, LOW, mode="same")
    spectrum_source = np.pad(source, WIDTH // 2)
    eligible = np.isfinite(hz) & wave.reshape(-1, 640).any(axis=1)
    runs = np.flatnonzero(np.diff(np.r_[False, eligible, False])).reshape(-1, 2)
    output = source.copy()
    for a, b in runs:
        n = (b-a)*640
        rate = np.repeat(hz[a:b], 640)
        phase0 = ((int(origin+a)*2654435761) % 65536) / 65536
        phase = 2*np.pi*(phase0 + np.cumsum(np.r_[0, rate[:-1]]) / 32000)
        signal, norm = np.zeros(n), np.zeros(n)
        for center in range(0, n+1, HOP):
            f = rate[min(center,n-1)]
            count = int(2500 // f)
            if not count:
                continue
            channels = np.arange(1,count+1)
            assignment = np.rint(FREQ / f).astype(int)
            use = (FREQ >= 80) & (FREQ <= 2500) & (assignment > 0) & (assignment <= count)
            src = spectrum_source[640*a+center:640*a+center+WIDTH]
            if len(src) != WIDTH:
                raise ValueError("Incomplete synthesis context")
            power = np.abs(np.fft.rfft(src * WINDOW))**2
            energy = np.bincount(assignment[use], weights=power[use], minlength=count+1)[1:]
            amplitude = AMPLITUDE_SCALE * np.sqrt(energy)
            amplitude[channels * f < 80] = 0
            first, end = max(0,center-WIDTH//2), min(n,center+WIDTH//2)
            taper = WINDOW[first-center+WIDTH//2:end-center+WIDTH//2]
            signal[first:end] += taper * (np.sin(phase[first:end,None] * channels) @ amplitude)
            norm[first:end] += taper
        contribution = .8*signal/np.maximum(norm,1e-8) - .4*low[a*640:b*640]
        edge = np.sin(np.linspace(0,np.pi/2,160))**2
        contribution[:160] *= edge
        contribution[-160:] *= edge[::-1]
        output[a*640:b*640] += contribution
    rounded = np.rint(output)
    result = np.clip(rounded, -31456, 31456).astype(np.int16)
    np.testing.assert_array_equal(result.reshape(-1,640)[~eligible],wave.reshape(-1,640)[~eligible])
    return result, int(np.count_nonzero(np.abs(rounded) > 31456))


def main():
    checked(HERE/"voiced-playback.md", PIN)
    headroom = read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")
    records = {}
    for name in ["nov28", *(f"s{i:02}" for i in range(5,41,5))]:
        row = headroom["sources"][name]["candidate"]
        source = checked(ROOT/row["path"], row["sha256"])
        fs, wave = wavfile.read(source)
        if fs != 32000:
            raise ValueError("Different speech clock")
        if name == "nov28":
            meta = read(WORK/"sealed.json")
            if meta["speech"] != sha(source):
                raise ValueError("Different original IQ speech estimate")
            direct = checked(WORK/"pitch.npz", meta["pitch"])
            with np.load(direct) as z:
                origin, hz = int(z["origin"]), z["hz"]
        else:
            direct = FIELD/"speaker-diversity/holdouts"/name/"projected.npz"
            origin, hz = frequencies_from_words(direct)
        ix = np.isfinite(hz)
        shifted = hz.copy()
        shifted[ix] = np.roll(hz[ix], int(ix.sum())//2)
        arms = {}
        for arm, f in (("received", hz),("rotated",shifted)):
            result, touched = treatment(wave, f, origin)
            path = WORK/f"{name}-voiced-{arm}.wav"
            wavfile.write(path, 32000, result)
            arms[arm] = dict(sha256=sha(path), limit_exceedances=touched,
                             rails=int(np.count_nonzero(np.abs(result.astype(int)) >= 32767)))
        records[name] = dict(source=sha(source), pitch_source=sha(direct), first_word=origin, words=len(hz),
                             eligible=int(ix.sum()), arms=arms)
        print(name, int(ix.sum()), flush=True)
    save(WORK/"voiced-seal.json",dict(protocol=PIN, code=sha(Path(__file__)), files=records))


if __name__ == "__main__":
    main()
