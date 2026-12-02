"""Seal the off-channel 6100 kHz audio from three original 912 kHz-wide IQ files."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import hilbert, welch
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'nov19-same-iq-reference'
PROTOCOL = '875ad1b1ef800dd6bf03eec6abe5d9a613cf1fb4b1c36a743793f7ca46eaed37'
sys.path[:0] = [str(ROOT/'scripts'),str(HERE.parent/'simulcast-validation/sideband-reference')]
from resample_iq import convert_cs8
from receive_am import check_region, filt

RATE = 12000
INPUTS = {'170052':(FIELD/'nov19-170052/170052.cs8','59cc8ec14ca8c7ac3c55e740e07367a04fb31fdd42654f40989b1018a28d77e3'),
          '170940':(FIELD/'nov19-duet/170940.cs8','ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042'),
          '173139':(ROOT/'work/dec01-iq/nov19-level/original.cs8','0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f')}


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'input differs: {path}')
    return path


def save(path,j):
    with path.open('x') as f:
        json.dump(j,f,indent=2,allow_nan=False)
        f.write('\n')


def analyze(key,directory):
    path,pin = INPUTS[key]
    checked(path,pin)
    wav = directory/(key+'-channel.wav')
    convert_cs8(path,wav,912000,RATE,-40000)
    pair,rate = sf.read(wav)
    signal = pair[:,0]+1j*pair[:,1]
    if rate!=RATE or len(signal)!=(path.stat().st_size//2+75)//76:
        raise ValueError('channelized IQ clock differs')
    seconds = len(signal)//RATE
    raw = signal[:seconds*RATE].reshape(seconds,RATE)
    hz = np.fft.fftfreq(RATE,1/RATE)
    band = abs(hz)<=180
    peaks = hz[band][np.abs(np.fft.fft(raw*np.hanning(RATE),axis=1)[:,band]).argmax(axis=1)]
    center = float(np.median(peaks))
    base = signal*np.exp(-2j*np.pi*center*np.arange(len(signal))/RATE)
    carrier = filt(base,12,'lowpass')
    coherent = base*np.conj(carrier)/np.maximum(abs(carrier),1e-30)
    audio = filt(coherent,(70,5200),'bandpass')
    q = hilbert(audio.imag).imag
    upper,lower = audio.real-q,audio.real+q
    def noise(x):
        hz,p = welch(x[:seconds*RATE].reshape(seconds,RATE),fs=RATE,nperseg=1024,noverlap=512,detrend=False,axis=-1)
        return np.median(p[:,(hz>=3900)&(hz<=4800)],axis=1)
    up,lo = noise(upper),noise(lower)
    weights = np.clip(lo/np.maximum(up+lo,1e-30),.1,.9)
    mixed = np.interp(np.arange(len(signal)),RATE*(np.arange(seconds)+.5),weights)
    result = filt(mixed*upper+(1-mixed)*lower,(100,3400),'bandpass')
    regions = []
    for start in range(0,seconds-1,2):
        ix = slice(start*RATE,(start+2)*RATE)
        regions.append(dict(start=start,stop=start+2,**check_region(upper[ix],lower[ix],result[ix],carrier[ix],base[ix])))
    dest = directory/(key+'-am.npy')
    np.save(dest,result.astype('<f8'),allow_pickle=False)
    return dict(raw_sha256=pin,source_pairs=path.stat().st_size//2,selected_rf_khz=6100,center_relative_hz=center,
                rate=RATE,samples=len(signal),unscored_tail_samples=len(signal)% (2*RATE),file=dest.name,sha256=digest(dest),
                eligible_seconds=2*sum(r['eligible'] for r in regions),peak_by_second=peaks.tolist(),regions=regions)


if __name__=='__main__':
    checked(HERE/'protocol.md',PROTOCOL)
    WORK.mkdir(exist_ok=True,parents=True)
    rows = {k:analyze(k,WORK) for k in INPUTS}
    save(WORK/'rf.json',dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),sources=rows))
