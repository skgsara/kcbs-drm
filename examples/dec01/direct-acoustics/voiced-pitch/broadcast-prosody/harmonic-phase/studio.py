"""Measure causal spectral phase on the same signed speech and received pitch."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, firwin

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forecast import AC, ROOT, WORK, checked, read, save, sha
from harmonic import FREQUENCIES, RATE, SCALE, WIDTH, WINDOW, render
from voiced import frequencies_from_words
from voiced_score import estoi

PIN = "ee40ffc793ce14ba193b80203a50ee05947672361a4f4805496c9ed8f1bf015f"
ARMS = ("incumbent","minimum","reversed","dispersed")


def minimum_phase(coeff):
    # At least one extra high harmonic makes every observed amplitude independent
    # of the real-valued Nyquist bin. The DC and Nyquist extend the adjacent level.
    amp = np.r_[coeff[0], coeff, coeff[-1]]
    amp = np.maximum(amp, max(amp.max()*1e-3, 1e-12))
    cep = np.fft.irfft(np.log(amp))
    mid = len(cep)//2
    cep[1:mid] *= 2
    cep[mid+1:] = 0
    return np.fft.rfft(cep).imag[1:-1]


def waveforms(wave,pitch,first):
    x = wave.astype(float)
    low = fftconvolve(x,firwin(257,[80,4000],pass_zero=False,fs=RATE),mode="same")
    pad = np.pad(x,WIDTH//2)
    original = np.zeros_like(x)
    added = {arm: np.zeros_like(x) for arm in ARMS}
    eligible = np.isfinite(pitch) & wave.reshape(-1,640).any(axis=1)
    starts = np.flatnonzero(np.diff(np.r_[False,eligible,False])).reshape(-1,2)
    ramp = np.sin(np.linspace(0,np.pi/2,160))**2
    for a,b in starts:
        rate = np.repeat(pitch[a:b],640)
        n = len(rate)
        ph0 = ((int(first+a)*2654435761)%65536)/65536
        phase = 2*np.pi*(ph0+np.cumsum(np.r_[0,rate[:-1]])/RATE)
        norm = np.zeros(n)
        begin = a*640
        seg = slice(begin,b*640)
        for c in range(0,n+1,320):
            f = rate[min(c,n-1)]
            count = int(4000//f)
            if not count:
                continue
            k = np.arange(1,count+1)
            labels = np.rint(FREQUENCIES/f).astype(int)
            bins = (FREQUENCIES>=80) & (FREQUENCIES<=4000) & (labels>=1) & (labels<=count)
            spec = np.fft.rfft(pad[begin+c:begin+c+WIDTH]*WINDOW)
            coef = SCALE*np.sqrt(np.bincount(labels[bins],abs(spec[bins])**2,minlength=count+1)[1:])
            curve = minimum_phase(coef)
            coef[k*f<80] = 0
            phases = (0,curve,-curve,-np.pi*k*(k-1)/count)
            lo,hi = max(0,c-640),min(n,c+640)
            taper = WINDOW[lo-c+640:hi-c+640]
            norm[lo:hi] += taper
            base = phase[lo:hi,None]*k
            for arm, delta in zip(ARMS,phases):
                added[arm][begin+lo:begin+hi] += taper*(np.sin(base+delta)@coef)
        edge = np.ones(n)
        edge[:160],edge[-160:] = ramp,ramp[::-1]
        original[seg] = low[seg]*edge
        for y in added.values():
            y[seg] *= edge/np.maximum(norm,1e-8)
    for arm,tone in added.items():
        y,health = render(wave,(original,tone),1.)
        assert not y.reshape(-1,640)[~wave.reshape(-1,640).any(axis=1)].any()
        yield arm,y,health


def studio():
    checked(HERE/"protocol.md",PIN)
    data = read(HERE.parent/"envelope-diagnostic/estimator/studio.json")["sources"]
    metadata = read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    results = {}
    # Constant magnitude has a flat minimum-phase response.
    np.testing.assert_allclose(minimum_phase(np.ones(18)),0,atol=1e-12)
    for name,spec in data.items():
        prior = metadata[name]["candidate"]
        path = checked(ROOT/prior["path"],prior["sha256"])
        rate,x = wavfile.read(path)
        ref = spec["stock"]
        baseline = spec["carrier"]
        reference = wavfile.read(checked(ROOT/ref["path"],ref["sha256"]))[1]
        incumbent = wavfile.read(checked(ROOT/baseline["path"],baseline["sha256"]))[1]
        projected = spec["local_projection"]
        first,hz = frequencies_from_words(checked(ROOT/projected["path"],projected["sha256"]))
        assert rate==RATE and len(reference)==len(x)==len(hz)*640
        rows = {}
        for arm,y,health in waveforms(x,hz,first):
            if arm == "incumbent":
                np.testing.assert_array_equal(y,incumbent)
            rms = float(np.sqrt(np.mean(y.astype(float)**2)))
            peak = int(np.abs(y.astype(int)).max())
            rows[arm] = dict(estoi=estoi(reference,y),rms_dbfs=float(20*np.log10(rms/32768)),
                crest_db=float(20*np.log10(peak/rms)),**health)
        results[name]=dict(eligible=int(np.isfinite(hz).sum()),scores=rows)
        print(name,flush=True)
    improvement = {}
    for arm in ("incumbent","reversed","dispersed"):
        changes = np.array([r["scores"]["minimum"]["estoi"]-r["scores"][arm]["estoi"] for r in results.values()])
        improvement[arm] = dict(median=float(np.median(changes)),positive=int((changes>0).sum()))
    base = improvement["incumbent"]
    passed = base["median"]>=.002 and base["positive"]>=5 and all(v["median"]>0 for v in improvement.values())
    save(HERE/"studio.json",dict(protocol=PIN,code=sha(Path(__file__)),inputs=sha(HERE.parent/"envelope-diagnostic/estimator/studio.json"),
         results=results,paired=improvement,proceed=passed))


if __name__=="__main__":
    studio()
