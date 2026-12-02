"""Assess the +4995 Hz line on disjoint windows in the original IQ recordings."""
import argparse
import hashlib
import json
import os
from pathlib import Path

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np
from scipy import signal
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CENTERS = (4995, -4995, 3995, 5495)
BANDS = ((150, 750), (750, 1500), (1500, 2800), (2800, 4000))
STARTS = (16, 56, 136, 176, 216, 256, 296)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db(power):
    return float(10*np.log10(max(power, 1e-30)))


def local_line(freq, pxx, center):
    near = np.flatnonzero(abs(freq-center) <= 15)
    peak = near[np.argmax(pxx[near])]
    distance = abs(freq-freq[peak])
    floor = np.median(pxx[(distance >= 30) & (distance <= 90)])
    return float(freq[peak]), db(pxx[peak]/floor)


def coherency_bins(a, b):
    cross = np.mean(a * b.conj(), axis=0)
    denom = np.sqrt(np.mean(np.abs(a)**2, axis=0)*np.mean(np.abs(b)**2, axis=0))
    return cross / np.maximum(denom, 1e-30)


def sidebands(iq, fs, fc, bands):
    time = np.arange(len(iq))/fs
    z = iq * np.exp(-2j*np.pi*fc*time)
    carrier = signal.sosfiltfilt(signal.butter(4, 12, fs=fs, output="sos"), z)
    z = (z*carrier.conj()/np.maximum(np.abs(carrier), 1e-30))[fs:-fs]
    carrier_power = np.mean(abs(carrier[fs:-fs])**2)
    nfft = round(fs/4)
    n = len(z)//nfft
    w = signal.windows.hann(nfft, sym=False)
    spec = np.fft.fft(z[:n*nfft].reshape(n,nfft)*w, axis=1)
    bin_no = np.arange(1, nfft//2)
    fr = bin_no*fs/nfft
    upper, lower = spec[:, bin_no], spec[:, -bin_no].conj()
    c = coherency_bins(upper, lower)
    c_shift = coherency_bins(upper, np.roll(lower, 17, axis=0))
    up_power = np.mean(abs(upper)**2, axis=0)/(nfft*(w@w))
    lo_power = np.mean(abs(lower)**2, axis=0)/(nfft*(w@w))
    real_power = np.mean(abs((upper+lower)/2)**2, axis=0)
    quad_power = np.mean(abs((upper-lower)/2)**2, axis=0)
    out = {}
    for a,b in bands:
        selected = (fr>=a) & (fr<b) & (abs(fc)+fr < fs/2)
        if not selected.any():
            continue
        strength = float(np.median(abs(c[selected])**2))
        shifted = float(np.median(abs(c_shift[selected])**2))
        real = float(np.median(c[selected].real))
        up = up_power[selected].sum()
        lo = lo_power[selected].sum()
        out[f"{a}-{b}"] = dict(bins=int(selected.sum()), lowest_hz=float(fr[selected][0]),
                               highest_hz=float(fr[selected][-1]), paired_msc=strength, shifted_msc=shifted,
                               paired_minus_shifted=strength-shifted, inphase_coherency=real,
                               upper_to_lower_db=db(up/lo), upper_power_dbc=db(up/carrier_power),
                               lower_power_dbc=db(lo/carrier_power),
                               inphase_to_quadrature_db=db(real_power[selected].sum()/quad_power[selected].sum()),
                               passes=(strength>=.15 and real>=.25 and strength-shifted>=.10))
    return out


def window(iq, fs, centers, bands):
    freq, pxx = signal.welch(iq, fs, window="hann", nperseg=2*fs, noverlap=fs,
                             detrend=False, return_onesided=False)
    result = {}
    for target in centers:
        center, line_snr = local_line(freq, pxx, target)
        result[str(target)] = dict(peak_hz=center, line_to_local_median_db=line_snr,
                                   bands=sidebands(iq, fs, center, bands))
    return result


def synthetic():
    rng = np.random.default_rng(20261207)
    fs = 22050
    n = 16*fs
    def noise():
        return rng.normal(size=n)
    modulation = signal.sosfiltfilt(signal.butter(5, (150, 2800), btype="bandpass", fs=fs, output="sos"), noise())
    modulation /= np.std(modulation)
    oscillator = np.exp(2j*np.pi*4995*np.arange(n)/fs)
    background = .7*(noise()+1j*noise())
    out = {}
    for name, envelope, bg in (("am", 1 + .35*modulation, .5), ("weak_am", 1 + .35*modulation, 1.),
                                ("cw", 1., .5), ("pm", np.exp(.35j*modulation), .5)):
        out[name] = window(oscillator*envelope + bg*background, fs, (4995,), BANDS)["4995"]
    if not out["am"]["bands"]["150-750"]["passes"] or any(
        out[name]["bands"]["150-750"]["passes"] for name in ("cw","pm")
    ):
        raise ValueError("synthetic modulation controls failed")
    return out


def summarize(rows):
    out = {}
    for k in map(str,CENTERS):
        items = [r["centers"][k] for r in rows]
        lines = np.array([i["line_to_local_median_db"] for i in items])
        peaks = [i["peak_hz"] for i in items]
        bres = {}
        for band in items[0]["bands"]:
            obs = [i["bands"][band] for i in items]
            bres[band] = {label:float(np.median([s[label] for s in obs])) for label in
                          ("paired_msc", "shifted_msc", "paired_minus_shifted", "inphase_coherency",
                           "upper_to_lower_db", "upper_power_dbc", "lower_power_dbc",
                           "inphase_to_quadrature_db")}
            bres[band]["passing_windows"] = sum(s["passes"] for s in obs)
        out[k] = dict(peak_hz_min=min(peaks), peak_hz_max=max(peaks), median_line_db=float(np.median(lines)),
                      min_line_db=float(np.min(lines)), max_line_db=float(np.max(lines)),
                      above_12db=int((lines>=12).sum()), windows=len(rows), band_medians=bres)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--iq6140",type=Path,required=True)
    p.add_argument("--iq3205",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    hashes = {r["iq_name"]:r["iq_sha256"] for r in json.loads((HERE.parent/"reception.json").read_bytes())}
    protocol = sha(HERE/"protocol.md")
    if protocol != (HERE/"protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash mismatch")
    result = dict(protocol_sha256=protocol, scorer_sha256=sha(Path(__file__)), synthetic=synthetic(), sources={})
    for k,path in ((6140,args.iq6140),(3205,args.iq3205)):
        h = sha(path)
        if h!=hashes[path.name]:
            raise ValueError("unexpected IQ source identity")
        rows = []
        with sf.SoundFile(path) as wav:
            fs = wav.samplerate
            samples = len(wav)
            if wav.channels!=2:
                raise ValueError("expected stereo IQ input")
            starts = STARTS if k==6140 else STARTS[:4]
            bands = BANDS if k==6140 else BANDS[:1]
            for start in starts:
                wav.seek(start*fs)
                x = wav.read(16*fs, dtype="float64")
                if len(x)!=16*fs:
                    raise ValueError("incomplete registered window")
                r = window(x[:,0]+1j*x[:,1], fs, CENTERS, bands)
                rows.append(dict(start_seconds=start, centers=r))
        result["sources"][str(k)] = dict(file=path.name, sha256=h, fs=fs, n=samples, windows=rows, summary=summarize(rows))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
