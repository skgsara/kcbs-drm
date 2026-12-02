"""Build a three-band aperiodicity target and a power-normalized signed mixed excitation."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forecast import AC, FIELD, ROOT, WORK, checked, read, save, sha
from voiced import estimate_trajectory, generic_pitch_pairs, voiced_pitch_bounds
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_fec import generic_fec_class

PIN="3d9572fddb73e728d2dded62acc140713bb6cd2ec09d8e7c10596dd91bb2b4f4"
OUT=WORK/"mixed-excitation"
BANDS=((80,650),(650,1600),(1600,4000))
RATE=32000
WINDOW=np.hanning(1281)[:-1]
FREQ=np.fft.rfftfreq(1280,1/RATE)


def pcm(path):
    rate,y=wavfile.read(path,mmap=True)
    if rate!=RATE or y.ndim!=1 or y.dtype!=np.int16 or len(y)%640:
        raise ValueError("Expected native mono s16 waveform")
    return y


def observed(path,first,baseline):
    n=len(baseline)//640
    with np.load(path,allow_pickle=False) as z:
        coords=(20*z["ticks"].astype(np.int64)[:,None]+np.arange(20)).ravel()
        w=z["direct_octets"].reshape(-1,33)
        m=z["direct_octet_mask"].reshape(-1,33)
    inside=(coords>=first)&(coords<first+n)
    w,m,coords=w[inside].copy(),m[inside],coords[inside]
    assert not m[:,1::3].any() and np.all(np.diff(coords)>0)
    w[~m]=0
    low,high,_=voiced_pitch_bounds(w,m)
    use=np.isfinite(low).all(axis=1)
    hz=np.full(len(w),np.nan)
    if use.any():
        hz[use]=12800/estimate_trajectory(coords[use],low[use],high[use])[:,-1]
    pair=generic_pitch_pairs(w,m)[:,:,-1]
    same=np.isfinite(pair).all(axis=1)&(pair[:,0]==pair[:,1])
    hz[same]=12800/pair[same,0]
    ix=coords-first
    use=np.isfinite(hz)&baseline.reshape(-1,640)[ix].any(axis=1)
    w,m,ix,hz=w[use],m[use],ix[use],hz[use]
    g=joint_gain_bounds(w,m)
    _,energy=scaled_innovation_energy(w,m)
    mode=(w[:,0]&252)[:,None]
    fec=generic_fec_class(w,m)[:,None]
    start=np.r_[True,np.diff(ix)!=1]
    run=np.arange(len(ix))-np.maximum.accumulate(np.where(start,np.arange(len(ix)),0))+1
    loghz=np.log2(hz)
    delta=np.r_[0,np.diff(loghz)]
    delta[start]=0
    measured=np.c_[energy,loghz,delta,np.minimum(run,10),*g]
    x=np.c_[mode==np.array([80,88,152]),fec==np.arange(4),np.nan_to_num(measured),np.isfinite(measured)]
    return ix,hz,x


def target(wave,idx,hz):
    """Estimate the energy fraction that does not repeat at the receiver's supplied period."""
    times=idx[:,None]*640+np.arange(640)[None,:]
    lag=(RATE/hz)[:,None]
    a=np.maximum(times-np.floor(lag).astype(int), 0)
    b=np.maximum(a-1,0)
    frac=lag%1
    out=[]
    for lo,hi in BANDS:
        sos=butter(4,(lo,hi),fs=RATE,btype="bandpass",output="sos")
        y=sosfiltfilt(sos,wave.astype(float))
        now,prior=y[times],(1-frac)*y[a]+frac*y[b]
        denom=np.sqrt((now**2).sum(1)*(prior**2).sum(1))
        strength=np.divide((now*prior).sum(1),denom,out=np.zeros(len(idx)),where=denom>1e-8)
        out.append(1-np.clip(strength,0,1))
    return np.column_stack(out)


def render(baseline,context,idx,hz,noise_fraction):
    if len(context)!=len(baseline) or noise_fraction.shape!=(len(idx),3):
        raise ValueError("Inconsistent native excitation clock")
    n=len(baseline)
    fixed=np.repeat(idx*640,2)+np.tile([0,320],len(idx))
    a=np.pad(baseline,640)
    b=np.pad(context,640)
    frames=lambda s:np.lib.stride_tricks.sliding_window_view(s,1280)
    delta=np.zeros(n+1280)
    for begin in range(0,len(fixed),128):
        rows=np.arange(begin,min(begin+128,len(fixed)))
        pos=fixed[rows]
        h=np.fft.rfft(frames(a)[pos]*WINDOW)
        dry=np.fft.rfft(frames(b)[pos]*WINDOW)
        change=np.zeros_like(h)
        for band,(lo,hi) in enumerate(BANDS):
            f=(FREQ>=lo)&(FREQ<hi)
            harmonic=h[:,f]
            innovation=dry[:,f]*(1-np.exp(-2j*np.pi*FREQ[f]/hz[rows//2,None]))
            power=(abs(harmonic)**2).sum(1,keepdims=True)
            dot=(innovation*harmonic.conj()).real.sum(1,keepdims=True)
            innovation-=np.divide(dot,power,out=np.zeros_like(dot),where=power>1e-12)*harmonic
            energy=(abs(innovation)**2).sum(1,keepdims=True)
            valid=(power>1e-12)&(energy>1e-12)
            mix=np.where(valid,noise_fraction[rows//2,band,None],0.)
            ratio=np.divide(power,energy,out=np.zeros_like(power),where=valid)
            change[:,f]=(np.sqrt(1-mix)-1)*harmonic+np.sqrt(mix*ratio)*innovation
        block=np.fft.irfft(change)*WINDOW
        for start,piece in zip(pos,block,strict=True):
            delta[start:start+1280]+=piece
    use=np.zeros(n//640,bool)
    use[idx]=True
    ramp=np.sin(np.linspace(0,np.pi/2,160))**2
    weights=np.repeat(use,640).astype(float)
    for a,b in np.flatnonzero(np.diff(np.r_[False,use,False])).reshape(-1,2):
        weights[a*640:a*640+160]=ramp
        weights[b*640-160:b*640]=ramp[::-1]
    # Squared periodic-Hann windows on a quarter-window grid sum to 1.5.
    y=baseline+weights*delta[640:640+n]/1.5
    peak=float(np.abs(y).max(initial=0))
    scale=min(1.,31456/max(1.,peak))
    signed=np.rint(y*scale).astype("<i2")
    silent=~baseline.reshape(-1,640).any(1)
    health=dict(gain=scale,peak=int(np.abs(signed.astype(int)).max(initial=0)),
                rails=int(np.count_nonzero((signed==-32768)|(signed==32767))),
                filled_silent_words=int(signed.reshape(-1,640)[silent].any(1).sum()))
    assert not health["rails"] and not health["filled_silent_words"] and health["peak"]<=31456
    return signed,health
