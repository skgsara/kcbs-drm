"""Survey persistent off-grid RF carriers after independently measured pilot centering."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import WORK, PINS, read, save, sha

PIN = "8731093df2c35175236e61812c658939b6b88e93d72e1f015f366e266219ccf0"
DEST = WORK/"narrow-lines"


def spectrum(samples, rate):
    n = 8*rate
    f = np.arange(-36000,36000)/8
    local = np.fft.fftshift(np.fft.fft(samples*np.hanning(n)))
    power = 20*np.log10(np.maximum(abs(local[n//2-36000:n//2+36000]),1e-18))
    # Four-Hz, then 44-Hz median background is insensitive to isolated narrow carriers.
    background = median_filter(np.median(power.reshape(-1,32),axis=1),size=11,mode="nearest")
    return f, power - np.interp(f,f.reshape(-1,32).mean(axis=1),background)


def detect(reader, rate):
    levels = []
    for data in reader:
        f,excess = spectrum(data,rate)
        levels.append(excess)
    if not levels:
        return dict(windows=0,lines=[])
    levels = np.array(levels)
    middle = np.median(levels,axis=0)
    indices, _ = find_peaks(middle,height=15)
    lines = []
    for i in indices[np.argsort(middle[indices])[::-1]]:
        frequency = f[i]
        if min(abs(frequency-v) for v in (0,750,2250,3000)) <= 60:
            continue
        if abs(frequency - 46.875*round(frequency/46.875)) <= 3:
            continue
        if np.mean(levels[:,i]>12) < .60 or any(abs(row["hz"]-frequency)<15 for row in lines):
            continue
        lines.append(dict(hz=float(frequency),median_excess_db=float(middle[i]),
                          fraction_excess_12db=float(np.mean(levels[:,i]>12))))
        if len(lines)==4:
            break
    return dict(windows=len(levels),lines=lines)


def cases():
    rng=np.random.default_rng(20261204)
    fs = 12000
    n = 8*fs
    t = np.arange(n)/fs
    p = np.exp(2j*np.pi*750*t) + np.exp(2j*np.pi*1428.875*t)
    test = [(rng.normal(size=n)+1j*rng.normal(size=n))*.2+p for _ in range(8)]
    result = detect(test,fs)
    if [r["hz"] for r in result["lines"]] != [1428.875]:
        raise ValueError(f"Strong off-grid carrier or protected pilot not separated: {result}")
    return result


def main():
    if sha(HERE/"protocol.md")!=PIN:
        raise ValueError("Changed line selection")
    DEST.mkdir(exist_ok=True)
    control = cases()
    rows = {}
    for name,(iq,_) in PINS.items():
        directory = WORK/"repeat"/name
        source = directory/"constant/treated.wav"
        old = read(directory/"result.json")
        if sha(source)!=old["arms"]["constant"]["iq_sha256"] or old["iq_sha256"]!=iq:
            raise ValueError("Incorrect single-IQ input for spectral test")
        with sf.SoundFile(source) as file:
            def windows():
                for _ in range(len(file)//(8*file.samplerate)):
                    y = file.read(8*file.samplerate,dtype="float64")
                    yield y[:,0]+1j*y[:,1]
            data = detect(windows(),file.samplerate)
            rows[name]=dict(iq_sha256=iq,centered_sha256=sha(source),fs=file.samplerate,samples=len(file),**data)
    save(DEST/"survey.json",dict(protocol=PIN,code=sha(Path(__file__)),control=control,sources=rows))
    print({k:r["lines"] for k,r in rows.items()})


if __name__=="__main__":
    main()
