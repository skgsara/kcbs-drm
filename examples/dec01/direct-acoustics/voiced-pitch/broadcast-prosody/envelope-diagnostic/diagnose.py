"""Measure offline low-band envelope oracles without exporting reference-guided audio."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt
from scipy.signal.windows import hann

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from evaluate import load_module
from forecast import AC, PANELS, WORK, checked, read, save, sha
from voiced_score import estoi

PIN = "1a2a28c0d6325bc6e4f1c7a69e1b9b51c8a673e280e3d89f6bc388dedcbda19e"
WINDOW = hann(1280,sym=False)
CENTERS = 125 * 2.**(np.arange(15)/3)
FREQ = np.fft.rfftfreq(1280,1/32000)
BAND = butter(4,(125,3200),fs=32000,btype="bandpass",output="sos")


def frames(x):
    padded = np.pad(x,640)
    return np.lib.stride_tricks.sliding_window_view(padded,1280)[::320]


def synthesize(spectrum, length):
    x, norm = np.zeros(length+1280),np.zeros(length+1280)
    time = np.fft.irfft(spectrum) * WINDOW
    for i,frame in enumerate(time):
        section = slice(i*320,i*320+1280)
        x[section] += frame
        norm[section] += WINDOW**2
    return (x[640:640+length]/norm[640:640+length])


def corrected(x, guide):
    def rms(w):
        return np.sqrt(np.mean(sosfiltfilt(BAND,w)**2))
    magnitude = rms(x)/rms(guide)
    original = np.fft.rfft(frames(x)*WINDOW)
    ref = np.fft.rfft(frames(guide*magnitude)*WINDOW)
    unity = synthesize(original,len(x))
    if np.max(np.abs(unity-x))>1e-6:
        raise ValueError("Overlap-add unity reconstruction failed")
    gain = []
    for f in CENTERS:
        ix = (FREQ>=f*2**(-1/6)) & (FREQ<f*2**(1/6))
        energy = (np.abs(ref[:,ix])**2).sum(axis=1)
        before = (np.abs(original[:,ix])**2).sum(axis=1)
        gain.append(np.clip(10*np.log10((energy+1e-20)/(before+1e-20)),-18,18))
    bins = (FREQ>100) & (FREQ<3400)
    nodes = np.log(np.r_[100,CENTERS,3400])
    log_gain = np.column_stack([np.zeros(len(original)),*gain,np.zeros(len(original))])
    for row, curve in zip(original,log_gain,strict=True):
        row[bins] *= 10**(np.interp(np.log(FREQ[bins]),nodes,curve)/20)
    return synthesize(original,len(x))


def taper(mask):
    weight = np.zeros(len(mask)*640)
    ramp = np.sin(np.linspace(0,np.pi/2,160))**2
    for a,b in np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2):
        weight[640*a:640*b]=1.
        weight[640*a:640*a+160]=ramp
        weight[640*b-160:640*b]=ramp[::-1]
    return weight


def main():
    checked(HERE/"protocol.md",PIN)
    frozen = read(WORK/"mix-seal.json")["files"]["nov28"]
    fs, wave = wavfile.read(checked(WORK/"nov28-selected-received.wav",frozen["arms"]["received"]["sha256"]))
    if fs!=32000:
        raise ValueError("Unexpected IQ audio format")
    with np.load(checked(WORK/"pitch.npz",frozen["pitch_evidence"])) as data:
        use = np.isfinite(data["hz"])
    am = load_module("offline_oracle_sideband",AC/"simulcast-validation/sideband-reference/listening/compare.py")
    sides = am.sidebands()
    results={}
    for a,b in PANELS:
        x = wave[a*32000:b*32000].astype(float)
        eligible = use[a*50:b*50]
        ref = am.aligned(sides["lower"],a,len(x))
        guide = am.aligned(sides["upper"],a,len(x))
        wrong = am.aligned(sides["upper"],a+5,len(x))
        full, displacement = corrected(x,guide),corrected(x,wrong)
        scores = {"baseline":dict(estoi=estoi(ref,x),gain=1.),
                  "upper_vs_lower":dict(estoi=estoi(ref,guide))}
        for key,mask,new in (("pitched",eligible,full),("other",~eligible,full),("full",np.ones_like(eligible),full),
                             ("shifted",np.ones_like(eligible),displacement)):
            mixed = x+taper(mask)*(new-x)
            scale = min(1.,31456/max(1.,float(abs(mixed).max())))
            signed = np.rint(mixed*scale).astype("<i2")
            scores[key]=dict(estoi=estoi(ref,signed),gain=scale,
                peak=int(np.abs(signed.astype(int)).max()),rails=int(np.count_nonzero((signed==-32768)|(signed==32767))))
        diff=scores["full"]["estoi"]-scores["baseline"]["estoi"]
        for key in ("pitched","other"):
            scores[key]["fraction_of_full_gain"]=(scores[key]["estoi"]-scores["baseline"]["estoi"])/diff if diff else None
        results[f"{a}-{b}"]=dict(pitched_words=int(eligible.sum()),words=len(eligible),scores=scores)
    gate=all(r["scores"]["full"]["estoi"]-r["scores"]["baseline"]["estoi"]>=.15 and
             r["scores"]["full"]["estoi"]-r["scores"]["shifted"]["estoi"]>=.1
             for k,r in results.items() if k in ("57-76","95-114"))
    save(HERE/"results.json",dict(protocol=PIN,scorer=sha(Path(__file__)),received_wave=frozen["arms"]["received"]["sha256"],
        am_iq=am.am.IQ,reference_guided_diagnostic=True,panels=results,energy_direction_supported=gate))


if __name__ == "__main__":
    main()
