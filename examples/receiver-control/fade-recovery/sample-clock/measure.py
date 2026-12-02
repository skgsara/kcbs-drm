"""Measure pilot spacing and guard timing independently on one native IQ clock."""
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PIN = "4f95504949e916a8865c3f74c016ce333ff8a5e41d24972808d312e980af7068"
RATE = 12000
SYMBOL = 320
SECONDS = 8
FREQ = (750, 2250, 3000)
MODES = {"A": 288, "B": 256}
PAIRS = ((0, 1), (0, 2), (1, 2))


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def quadratic(p, i):
    a, b, c = np.log(np.maximum(p[i-1:i+2], 1e-100))
    den = 2*(a - 2*b + c)
    return i + (np.clip((a-c)/den, -.5, .5) if den else 0.)


def cyclic_prefix(x, useful):
    guard = SYMBOL - useful
    # Ignore resampling edges, then fold the lag products at nominal symbol length.
    a = x[2*SYMBOL:-2*SYMBOL]
    count = (len(a)-useful)//SYMBOL*SYMBOL
    left, right = a[:count], a[useful:useful+count]

    def rolling(values):
        fold = values.reshape(-1, SYMBOL).sum(axis=0)
        return np.convolve(np.r_[fold, fold[:guard-1]], np.ones(guard), "valid")

    numerator = np.abs(rolling(left.conj()*right))
    denominator = np.sqrt(rolling(abs(left)**2)*rolling(abs(right)**2))
    scores = numerator / np.maximum(denominator, 1e-30)
    idx = int(np.argmax(scores))
    return dict(phase=idx, coherence=float(scores[idx]), contrast=float(scores[idx]-np.median(scores)))


def common_offset(x):
    res = 1/SECONDS
    p = abs(np.fft.fft(x*np.hanning(len(x))))**2
    values = []
    for freq in FREQ:
        center = round(freq/res)
        band = np.arange(center-round(35/res), center+round(35/res)+1)
        i = int(band[np.argmax(p[band])])
        region = np.arange(center-round(60/res), center+round(60/res)+1)
        floor = np.median(p[region[abs(region-i) > round(3/res)]])
        if floor > 0 and p[i] >= 10*floor:
            values.append(float(quadratic(p,i)*res - freq))
    supports = []
    for i, fi in enumerate(values):
        for fj in values[:i]:
            if abs(fi-fj) <= .75:
                supports.append([v for v in values if abs(v-(fi+fj)/2) <= .75])
    return float(np.median(max(supports, key=len))) if supports else None


def analyze(x, epoch):
    cp = {mode:cyclic_prefix(x,useful) for mode,useful in MODES.items()}
    mode, other = sorted(MODES, key=lambda m:cp[m]["contrast"], reverse=True)
    guard = cp[mode]
    good = guard["coherence"] >= .20 and guard["contrast"] >= .10 and guard["contrast"] >= 1.5*cp[other]["contrast"]
    common = common_offset(x)
    row = dict(epoch=int(epoch), cp=cp, mode=mode if good else None, common_hz=common, residual_hz=[None]*3)
    if common is None or not good:
        return row
    useful = MODES[mode]
    t = np.arange(len(x))/RATE
    x = x*np.exp(-2j*np.pi*common*t)
    start = 2*SYMBOL + guard["phase"] + (SYMBOL-useful)//2
    starts = np.arange(start, len(x)-SYMBOL-useful, SYMBOL)
    block = x[starts[:,None]+np.arange(useful)]
    coeff = np.fft.fft(block,axis=1)[:,[round(f*useful/RATE) for f in FREQ]]
    nfft = 4096
    rate = RATE/SYMBOL
    centers = np.fft.fftshift(np.fft.fftfreq(nfft,1/rate))
    band = np.flatnonzero(abs(centers)<=.6)
    refband = (abs(centers)>=2)&(abs(centers)<=8)
    power = abs(np.fft.fftshift(np.fft.fft(coeff*np.hanning(len(starts))[:,None], nfft, axis=0),axes=0))**2
    for column, spectrum in enumerate(power.T):
        i = int(band[np.argmax(spectrum[band])])
        floor = np.median(spectrum[refband])
        if i in (band[0],band[-1]) or floor <= 0 or spectrum[i] < 10*floor:
            continue
        row["residual_hz"][column] = float((quadratic(spectrum,i)-nfft//2)*rate/nfft)
    return row


def fit(rows):
    halves = (rows[:len(rows)//2], rows[len(rows)//2:])
    frequency = {}
    for label, segment in (("early",halves[0]),("late",halves[1]),("all",rows)):
        used = [r for r in segment if all(x is not None for x in r["residual_hz"])]
        arr = np.array([r["residual_hz"] for r in used]).reshape(-1,3)
        groups = np.array([r["epoch"]//2 for r in used],int)
        value = {}
        for i,j in PAIRS:
            ppm = 1e6*(arr[:,j]-arr[:,i])/(FREQ[j]-FREQ[i])
            summary = None
            if len(ppm):
                rng = np.random.default_rng(20261202)
                blocks = [np.flatnonzero(groups==k) for k in np.unique(groups)]
                boot = [np.median(ppm[np.concatenate([blocks[v] for v in draw])])
                        for draw in rng.integers(len(blocks),size=(999,len(blocks)))]
                summary = dict(median=float(np.median(ppm)), ci95=np.quantile(boot,[.025,.975]).tolist())
            value[f"{FREQ[i]}-{FREQ[j]}"] = summary
        frequency[label] = dict(full_triplets=len(used),total=len(segment),pairs=value)

    mode_counts = {m:sum(r["mode"]==m for r in rows) for m in MODES}
    dominant = max(MODES,key=mode_counts.get)
    timing = {}
    for label,segment in zip(("early","late"),halves,strict=True):
        qualified = [r for r in segment if r["mode"] == dominant]
        slopes = []
        for i, a in enumerate(qualified):
            for b in qualified[i+1:]:
                sec = (b["epoch"]-a["epoch"])*SECONDS
                if 24<=sec<=96:
                    # Measured signal with positive frequency stretch has an earlier symbol boundary.
                    delta = ((b["cp"][dominant]["phase"]-a["cp"][dominant]["phase"]+160)%320)-160
                    slopes.append(-1e6*delta/(RATE*sec))
        timing[label] = dict(pairs=len(slopes), ppm=float(np.median(slopes)) if slopes else None,
                             p10_p90=np.quantile(slopes,[.1,.9]).tolist() if slopes else None)
    early = frequency["early"]["pairs"]["750-3000"]
    target = early["median"] if early else 0.
    tolerance = max(8,abs(target)/2)
    def agrees(v):
        return v is not None and v*target>0 and abs(target-v)<=tolerance
    checks = dict(practical_scale=10<=abs(target)<=100,
                  two_time_halves=all(frequency[k]["full_triplets"]>=5 for k in ("early","late")),
                  pair_agreement=all(info is not None and agrees(info["median"])
                    for k in ("early","late") for info in frequency[k]["pairs"].values()),
                  adjacent_intervals=all(info is not None and all(t*target>0 for t in info["ci95"])
                    for key,info in frequency["all"]["pairs"].items() if key!="750-3000"),
                  independent_guard=all(v["pairs"]>=8 and agrees(v["ppm"]) for v in timing.values()))
    return dict(qualified=all(checks.values()),gates=checks,discovery_ppm=target if early else None,
                dominant_mode=dominant if mode_counts[dominant] else None,mode_counts=mode_counts,
                frequency=frequency,guard=timing)


def authored(epoch, mode, ppm, common, biased):
    useful = MODES[mode]
    t = np.arange(RATE*SECONDS)/RATE
    # Position in a continuous transmitted lattice, including the physical time-scale error.
    left = epoch*RATE*SECONDS
    pos = (left+np.arange(len(t)))*(1+ppm/1e6)+37.
    first = int(np.floor(pos[0]/SYMBOL))
    last = int(np.floor(pos[-1]/SYMBOL))+1
    rng = np.random.default_rng(718+first)
    n = last-first+1
    spectrum = np.zeros((n,useful),complex)
    ks = np.r_[np.arange(-useful//3,0),np.arange(1,useful//3)]
    spectrum[:,ks] = rng.choice(np.array([1+1j,1-1j,-1+1j,-1-1j])/np.sqrt(2),size=(n,len(ks)))
    symbols = np.arange(first,last+1)
    for i,f in enumerate(FREQ):
        b = round(f*useful/RATE)
        phase = .7+i + 2*np.pi*((f*(SYMBOL-useful)/RATE)%1)
        # All reference frequencies complete an integer number of turns in a whole symbol.
        added = .18 if biased and i==1 else 0.
        spectrum[:,b] = 2*np.exp(1j*(phase+2*np.pi*added*symbols*SYMBOL/RATE))
    sig = np.fft.ifft(spectrum,axis=1)*np.sqrt(useful)
    transmitted = np.concatenate([sig[:,-(SYMBOL-useful):],sig],axis=1).ravel()
    observed = np.interp(pos-first*SYMBOL,np.arange(len(transmitted)),transmitted)
    noise = rng.normal(size=(len(t),2)) @ np.array([.28,.28j])
    return observed*np.exp(2j*np.pi*common*t)+noise


def controls():
    cases = [("fast","B",60,11,False),("slow","A",-60,-17,False),
             ("common_only_B","B",0,23,False),("common_only_A","A",0,-12,False),
             ("middle_only","B",0,4,True)]
    result = {}
    for name,mode,ppm,common,biased in cases:
        rows = [analyze(authored(i,mode,ppm,common,biased),i) for i in range(32)]
        report = fit(rows)
        assert report["dominant_mode"] == mode
        assert report["qualified"]==bool(ppm), (name,report)
        assert abs(report["discovery_ppm"]-ppm)<=8, (name,report)
        result[name] = dict(injected_ppm=ppm, common_hz=common, shifted_middle_hz=.18 if biased else 0, result=report)
    return result


def on_air():
    result = {}
    base = ROOT/"work/dec02-spectrum/narrow-runtime"
    for name in ("original-6140","edogawa","original-3205","member"):
        r = json.loads((base/name/"radio/report.json").read_bytes())
        src = Path(r["source"])
        sig_hash = sha(src)
        assert sig_hash == json.loads((base/name/"report.json").read_bytes())["iq_sha256"]
        rows = []
        with sf.SoundFile(src) as f:
            rate = f.samplerate
            count = len(f)//(rate*SECONDS)
            epochs = np.unique(np.linspace(0,count-1,min(64,count)).round().astype(int))
            for i in epochs:
                f.seek(int(i)*rate*SECONDS)
                x = f.read(rate*SECONDS,dtype="float64")
                a = x[:,0]+1j*x[:,1]
                g = gcd(RATE,rate)
                y = resample_poly(a,RATE//g,rate//g) if rate!=RATE else a
                assert len(y)==RATE*SECONDS
                rows.append(analyze(y,i))
        result[name] = dict(iq=src.name,sha256=sig_hash,rate=rate,available_epochs=count,report=fit(rows),measurements=rows)
    return result


if __name__=="__main__":
    assert sha(HERE/"protocol.md")==PIN
    if sys.argv[1:]==["controls"]:
        save(HERE/"controls.json",dict(protocol=PIN,scorer=sha(Path(__file__)),cases=controls()))
    elif sys.argv[1:]==["broadcast"]:
        previous=json.loads((HERE/"controls.json").read_bytes())
        assert previous["protocol"]==PIN and previous["scorer"]==sha(Path(__file__))
        save(HERE/"results.json",dict(protocol=PIN,scorer=previous["scorer"],controls=sha(HERE/"controls.json"),inputs=on_air()))
    else:
        raise SystemExit("specify controls or broadcast")
