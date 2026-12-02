"""Estimate harmonic phase locally from the signed broadband carrier of one IQ."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import half_hop_runtime as runtime
bass=runtime.artist.bass
HOP=bass.HOP
RATE=bass.RATE


def anchored(broadband, frequencies, targets, origin=0.):
    n=len(frequencies)
    centers=HOP*np.arange(n)+HOP//2
    t=np.arange(n*HOP)
    signed=broadband.reshape(-1).astype(float)
    f=np.interp(t,centers,frequencies)
    phi=origin+np.cumsum((2*np.pi/RATE)*f)
    window=np.hanning(3841)
    offsets=np.arange(-1920,1921)
    # Each centre has its own short-time frequency demodulator. Build at most
    # 64 windows at a time so radio duration does not determine peak memory.
    phase=np.empty((n,7),complex)
    floor=np.empty(n)
    for start in range(0,n,64):
        end=min(n,start+64)
        ix=centers[start:end,None]+offsets
        available=(ix>=0)&(ix<len(signed))
        ix=np.clip(ix,0,len(signed)-1)
        win=window*available
        win=win/win.sum(axis=1,keepdims=True)
        samples=signed[ix]
        floor[start:end]=.05*np.sqrt(np.sum(win*samples*samples,axis=1))
        demod=win*samples
        harmonic=np.exp(-1j*phi[ix])
        factor=harmonic.copy()
        for k in range(7):
            phase[start:end,k]=2*np.sum(demod*factor,axis=1)
            factor*=harmonic
    y=np.zeros(len(t))
    q=np.zeros(len(t))
    for start in range(0,len(t),640*128):
        stop=min(start+640*128,len(t))
        times=t[start:stop]
        threshold=np.interp(times,centers,floor)
        for k in range(7):
            z=np.interp(times,centers,phase[:,k])
            norm=np.sqrt(abs(z)**2 + threshold**2)
            unit=np.divide(z,norm,out=np.zeros_like(z),where=norm>0)
            a=np.interp(times,centers,np.maximum(0.,64*np.expm1(targets[:,k])))
            value=a*(f[start:stop]*(k+1)<450)*unit*np.exp(1j*(k+1)*phi[start:stop])
            y[start:stop]+=value.real
            q[start:stop]-=value.imag
    return y,q


def signed_bass(coarse,carrier,targets):
    """Apply the original low-band taper, residual and normalized overlap add."""
    n=len(targets)
    y=np.zeros(n*HOP)
    norm=np.zeros(n*HOP)
    for row in range(n):
        off=HOP*row-bass.PAD
        lo,hi=max(0,off),min(len(y),off+len(bass.WINDOW))
        base=np.fft.rfft(bass.windowed(coarse,off))
        harmonic=np.fft.rfft(bass.windowed(carrier,off))[:len(bass.BINS)]
        s=base[:len(bass.BINS)]
        unit=np.divide(s,abs(s),out=np.ones_like(s),where=abs(s)>0)
        residual=np.maximum(0.,np.expm1(targets[row,7:]))
        base[:len(bass.BINS)]=s*(1-bass.TAPER)+bass.TAPER*(harmonic+residual*unit)
        cut=slice(lo-off,hi-off)
        y[lo:hi]+=(np.fft.irfft(base)*bass.WINDOW)[cut]
        norm[lo:hi]+=(bass.WINDOW*bass.WINDOW)[cut]
    return np.clip(np.rint(y/norm),-32768,32767).astype('<i2').reshape(-1,HOP)


def render(words,coords,models):
    base,regression,period,bass_model,weights=models
    n=len(coords)
    prior=runtime.REFINE.predict_run(words,regression)
    broad=np.empty((n,HOP),np.int16)
    for start in range(0,n,runtime.BLOCK):
        end=min(n,start+runtime.BLOCK)
        lo,hi=max(0,start-runtime.BASE.HALO_FRAMES),min(n,end+runtime.BASE.HALO_FRAMES)
        pcm=runtime.REFINE.render_block(words[lo:hi],coords[lo:hi],base,regression,prior[lo:hi])
        broad[start:end]=pcm[start-lo:end-lo]
    hz=runtime.artist.period.HZ[runtime.artist.period.infer(words,period)[0]]
    targets=bass.predict(words,bass_model)
    a,q=anchored(broad,hz,targets)
    orig=np.empty(n*HOP)
    bass.write_carrier(orig,hz,targets)
    out={}
    for name,carrier in [('current',orig),('anchored',a),('quadrature',q)]:
        signed=signed_bass(broad.ravel(),carrier,targets)
        out[name]=np.concatenate(list(runtime.correct_signed(words,signed,prior,weights)))
    return out
