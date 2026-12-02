"""Separate the carriers and freeze RF quality measurements before programme comparison."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.signal import hilbert,welch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=ROOT/'work/dec02-spectrum/paired-cf32'
base=ROOT/'examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/receive_am.py'
spec=spec_from_file_location('coherent_am',base)
am=module_from_spec(spec)
spec.loader.exec_module(am)
SOURCES={'3250':('3250000-12k.cf32','2bed0374141a70014ccb48ee08bae99a536d7d05bd281543a809ce137bbc359a'),
         '999':('999000-12k.cf32','20fc9e017004f8e96707753758f35d023b78091770acad0a229c525925d1cf7a')}


def measure(name,file,pin):
    p=OUT/file
    if am.digest(p)!=pin:
        raise ValueError('changed public RF source')
    raw=np.fromfile(p,'<c8')
    rate=am.FS
    if len(raw)!=300*rate or not np.isfinite(raw).all():
        raise ValueError('incorrect 300 second IQ')
    omega=np.fft.fftfreq(rate,1/rate)
    search=np.flatnonzero(abs(omega)<=180)
    spectrum=abs(np.fft.fft(raw.reshape(-1,rate)*np.hanning(rate),axis=1))
    by_second=omega[search[np.argmax(spectrum[:,search],axis=1)]]
    residual=float(np.median(by_second))
    tuned=raw*np.exp(-2j*np.pi*residual*np.arange(len(raw))/rate)
    carrier=am.filt(tuned,12,'lowpass')
    aligned=tuned*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    audio=am.filt(aligned,(70,5200),'bandpass')
    side=hilbert(audio.imag).imag
    upper,lower=audio.real-side,audio.real+side
    def noise(signal):
        hz,power=welch(signal.reshape(-1,rate),fs=rate,nperseg=1024,noverlap=512,detrend=False,axis=-1)
        return np.median(power[:,(hz>=3900)&(hz<=4800)],axis=1)
    nu,nl=noise(upper),noise(lower)
    weight=np.clip(nl/np.maximum(nu+nl,1e-30),.1,.9)
    smooth=np.interp(np.arange(len(raw)),rate*(np.arange(len(weight))+.5),weight)
    combined=am.filt(smooth*upper+(1-smooth)*lower,(100,3400),'bandpass')
    rows=[]
    for start in range(0,300,2):
        ix=slice(start*rate,(start+2)*rate)
        rows.append(dict(start=start,**am.check_region(upper[ix],lower[ix],combined[ix],carrier[ix],tuned[ix])))
    target=OUT/f'am-{name}.npy'
    with target.open('xb') as f:
        np.save(f,combined.astype('<f8'),allow_pickle=False)
    return dict(iq_sha256=pin,saved_sha256=am.digest(target),rate=rate,pairs=len(raw),
                median_peak_hz=residual,eligible_seconds=2*sum(r['eligible'] for r in rows),
                median_carrier_db=float(np.median([r['carrier_db'] for r in rows])),regions=rows)


if __name__=='__main__':
    results={n:measure(n,*r) for n,r in SOURCES.items()}
    am.dump(OUT/'analog.json',dict(protocol_sha256=am.digest(HERE/'protocol.md'),sources=results))
