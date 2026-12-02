"""Demodulate the registered carrier and quantify its two measured sidebands offline."""
from pathlib import Path
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile
import soundfile as sf

from fetch import HERE, PIN, SITES
from listen import digest, read, save


def filtered(samples, low, high=None):
    cut = low if high is None else (low, high)
    form = 'lowpass' if high is None else 'bandpass'
    sos = signal.butter(5, cut, btype=form, fs=12000, output='sos')
    return signal.sosfiltfilt(sos, samples)


def baseband(path):
    taps = signal.firwin(801, 4300, fs=48000, window=('kaiser', 9.5))
    delay = len(taps)//2
    with sf.SoundFile(path) as source:
        n = len(source)
        assert source.samplerate==48000 and source.channels==2 and n==14400000
        out = np.empty(n//4, np.complex64)
        for start in range(0, n, 480000):
            stop = min(n,start+480000)
            lo, hi = max(0, start-delay), min(n, stop+delay)
            source.seek(lo)
            pair=source.read(hi-lo, dtype='float32')
            iq=pair[:,0]+1j*pair[:,1]
            osc=np.exp(2j*np.pi*22000*(np.arange(lo,hi)%48000)/48000).astype('complex64')
            grid = signal.oaconvolve(iq*osc, taps.astype('float32'), mode='same')
            out[start//4:stop//4] = grid[start-lo:stop-lo:4]
    return out


def main(inp, out, sites=SITES, part_index=0):
    assert digest(HERE/'protocol.md') == PIN
    for site in sites:
        part = read(inp/site/'parts.json')['parts'][part_index]
        src = inp/site/part['file']
        assert digest(src)==part['sha256']
        raw = baseband(src)
        freq,power = signal.welch(raw,12000,nperseg=12000,noverlap=6000,return_onesided=False,detrend=False)
        candidates=np.flatnonzero(abs(freq)<=150)
        carrier=float(freq[candidates[np.argmax(power[candidates])]])
        floor=(abs(freq-carrier)>50)&(abs(freq-carrier)<250)
        contrast=float(10*np.log10(power[candidates].max()/np.median(power[floor])))
        n=np.arange(len(raw))
        aligned = raw*np.exp(-2j*np.pi*carrier*(n%12000)/12000)
        pilot = filtered(aligned,12)
        synchronous=aligned*np.conj(pilot)/np.maximum(abs(pilot),1e-20)
        re=filtered(synchronous.real,75,3750)
        quadrature=signal.hilbert(filtered(synchronous.imag,75,3750)).imag
        upper=filtered(re-quadrature,100,3400)
        tracks={'upper':upper, 'upper-common':filtered(upper,200,1400),
                'lower-common':filtered(filtered(re+quadrature,100,3400),200,1400)}
        root=out/(site if part_index==0 else site+f'-part{part_index+1:02}')
        root.mkdir(parents=True,exist_ok=True)
        metadata={}
        for name,wave in tracks.items():
            scale=.92*32767/max(abs(wave))
            pcm=np.rint(wave*scale).astype('<i2')
            file=root/(name+'.wav')
            wavfile.write(file,12000,pcm)
            metadata[name]=dict(wav_sha256=digest(file), scale=float(scale), samples=len(wave))
        save(root/'am.json',dict(protocol=PIN,source=src.name,source_sha256=digest(src),code_sha256=digest(Path(__file__)),
                                 hz_relative_to_6100=carrier,carrier_db_above_local_median=contrast,tracks=metadata))
        print(site,carrier,contrast,flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),SITES if len(sys.argv)==3 else (sys.argv[3],),0 if len(sys.argv)==3 else int(sys.argv[4])-1)
