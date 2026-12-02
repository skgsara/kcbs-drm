"""Finite, sample-aligned single-IQ pilot derotation and optional impulse limiting."""
from itertools import combinations
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter

PILOTS=(750,2250,3000)


def observations(iq):
    periods=[]
    amplitude=[]
    with sf.SoundFile(iq) as src:
        fs=src.samplerate
        n=2*fs
        nfft=4*fs
        hann=np.hanning(n)
        env_block=round(.05*fs)
        for start in range(0,len(src),n):
            x=src.read(min(n,len(src)-start),dtype="float64")
            v=x[:,0]+1j*x[:,1]
            if not np.isfinite(v).all():
                raise ValueError("non-finite received samples")
            for k in range(0,len(v),env_block):
                amplitude.append((start+k,np.median(np.abs(v[k:k+env_block]))))
            if len(v)!=n:
                continue
            p=np.abs(np.fft.fft(v*hann,nfft))**2
            picks=[]
            for f in PILOTS:
                center=4*f
                k=center-140+int(np.argmax(p[center-140:center+141]))
                ind=np.arange(center-240,center+241)
                floor=np.median(p[ind[np.abs(ind-k)>12]])
                if floor<=0 or p[k]<10*floor:
                    continue
                a,b,c=np.log(np.maximum(1e-100,p[k-1:k+2]))
                denom=2*(a-2*b+c)
                frac=(a-c)/denom if denom else 0.
                picks.append((k+np.clip(frac,-.5,.5))/4-f)
            pairs=[pair for pair in combinations(picks,2) if abs(pair[0]-pair[1])<=.75]
            if pairs:
                support=max(pairs,key=lambda q:sum(abs(v-np.mean(q))<=.75 for v in picks))
                keep=[v for v in picks if abs(v-np.mean(support))<=.75]
                periods.append((start+n/2,float(np.median(keep)),float(np.ptp(keep))))
    frames=sf.info(iq).frames
    data=np.array(periods,float).reshape(-1,3)
    amp=np.array(amplitude,float)
    median=median_filter(amp[:,1],size=3,mode="nearest")
    qualified=len(data)>=max(5,.25*(frames//n))
    summary=dict(sample_rate=fs,frames=frames,complete_pilot_windows=frames//n,
                 qualified_pilot_windows=len(data),pilot_qualified=qualified)
    if qualified:
        t,hz,delta=data.T
        smooth=np.asarray([np.median(hz[(t>=p-4*fs)&(t<=p+4*fs)]) for p in t])
        survey=np.quantile(hz,[.05,.5,.95]).tolist()
        summary.update(pilot_common_hz_p05_p50_p95=survey,
                       median_qualified_pilot_spread_hz=float(np.median(delta)),
                       pilot_median_absolute_deviation_hz=float(np.median(np.abs(hz-survey[1]))))
        curve=(t,smooth)
    else:
        curve=None
    return curve,(amp[:,0].astype(np.int64),median),summary


def write_frontend(iq,out,method,curve,amplitude,summary):
    if method in ("tracked","constant") and curve is None:
        return dict(applied=False,reason="insufficient pilot evidence")
    amp_idx,background=amplitude
    changed=nonzero=clipped=0
    phase=0.
    with sf.SoundFile(iq) as src, sf.SoundFile(out,"w",src.samplerate,2,subtype="PCM_16") as dst:
        fs=src.samplerate
        for first in range(0,len(src),2*fs):
            x=src.read(min(2*fs,len(src)-first),dtype="float64")
            z=x[:,0]+1j*x[:,1]
            indexes=first+np.arange(len(z))
            if method=="limited":
                level=4.5*background[np.searchsorted(amp_idx,indexes,side="right")-1]
                size=np.abs(z)
                nonzero+=int((size>0).sum())
                keep=(size>level)&(size>0)
                changed+=int(keep.sum())
                z[keep]*=level[keep]/size[keep]
                y=np.column_stack((z.real,z.imag))
            else:
                if method=="constant":
                    hz=np.full(len(z),summary["pilot_common_hz_p05_p50_p95"][1])
                elif method=="tracked":
                    hz=np.interp(indexes,*curve)
                else:
                    raise ValueError("unknown filtering strategy")
                turns=np.cumsum(np.r_[0.,hz/fs])+phase
                z*=np.exp(-2j*np.pi*turns[:-1])
                phase=turns[-1]%1
                y=np.column_stack((z.real,z.imag))
            clipped+=int(np.count_nonzero((y< -1)|(y>32767/32768)))
            dst.write(np.clip(np.rint(y*32768),-32768,32767).astype(np.int16))
        if dst.tell()!=src.frames:raise ValueError("incomplete IQ transform")
    info=dict(applied=True,clipped_components=clipped)
    if method=="limited":
        frac=changed/max(nonzero,1)
        info.update(nonzero_samples=nonzero,changed_samples=changed,changed_fraction=frac)
        if not .00001<=frac<=.005:
            out.unlink()
            info.update(applied=False,reason="changed fraction outside registered limits")
    return info
