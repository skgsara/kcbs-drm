"""Absolute-frequency upper partials and deterministic signed resynthesis."""
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import convolve1d, uniform_filter1d

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
sys.path.insert(0,str(ROOT/'scripts'))
import kcbs_music_repeat_rate as period

SR,HOP,SIZE,NFFT=32000,640,3200,6400
WINDOW=np.hanning(SIZE)
PAD=(SIZE-HOP)//2
FREQ=np.fft.rfftfreq(NFFT,1/SR)
BINS=np.arange(70,401)
MIDI=np.arange(65,96)
GRID=440*2**((MIDI-69)/12)
NB=len(MIDI)
LOG2=np.log(2)
SIDE=[np.flatnonzero((abs(12*np.log2(np.maximum(FREQ,1)/f))>=1.5)&
                     (abs(12*np.log2(np.maximum(FREQ,1)/f))<=3.5)) for f in FREQ[BINS]]
ENERGY=[np.flatnonzero(abs(12*np.log2(np.maximum(FREQ,1)/f))<=2) for f in GRID]
EQUIVALENT=2/np.sqrt(NFFT*np.sum(WINDOW**2))


def windows(x):
    x=np.asarray(x,dtype=float).reshape(-1)
    if len(x)%HOP or not len(x):
        raise ValueError('Expected complete nonempty 20 ms words')
    return np.lib.stride_tricks.sliding_window_view(np.pad(x,PAD),SIZE)[::HOP]


def spectrum(pcm):
    return np.fft.rfft(windows(pcm)*WINDOW,n=NFFT,axis=1)


def peak_batch(z):
    mag=abs(z)
    log=np.log(np.maximum(mag,1.e-15))
    mid=mag[:,BINS]
    local=(mid>mag[:,BINS-1]) & (mid>mag[:,BINS+1]) & (mid>=mid.max(axis=1)[:,None]*10**(-30/20))
    for k,bins in enumerate(SIDE):
        rows=np.flatnonzero(local[:,k])
        if len(rows):
            floor=np.median(mag[np.ix_(rows,bins)],axis=1)
            local[rows,k]&=mid[rows,k]>=10**(.3)*floor
    on=np.arange(len(z))
    hz=np.zeros((len(z),3)); ampl=np.zeros_like(hz); ratio=np.zeros_like(hz)
    den=log[:,BINS-1]-2*log[:,BINS]+log[:,BINS+1]
    d=.5*np.divide(log[:,BINS-1]-log[:,BINS+1],den,out=np.zeros_like(den),where=den<0)
    f=5*(BINS+np.clip(d,-.5,.5))
    local&=(f>=350)&(f<=2000)
    for rank in range(3):
        ix=np.argmax(np.where(local,mid,-1.),axis=1)
        ok=local.any(axis=1)
        got=f[on,ix]
        hz[ok,rank]=got[ok]
        ampl[ok,rank]=mid[on,ix][ok]
        nearest=np.clip(np.rint(69+12*np.log2(got/440)).astype(int)-65,0,NB-1)
        for note in np.unique(nearest[ok]):
            rows=np.flatnonzero(ok & (nearest==note))
            e=EQUIVALENT*np.sqrt(np.sum(mag[np.ix_(rows,ENERGY[note])]**2,axis=1))
            ratio[rows,rank]=np.clip(2*ampl[rows,rank]/(WINDOW.sum()*np.maximum(e,1e-12)),0,1)
        local&=abs(12*np.log2(f/got[:,None]))>=1
    return hz,ampl,ratio


def extract(pcm):
    w=windows(pcm)
    pieces=[peak_batch(np.fft.rfft(w[i:i+192]*WINDOW,NFFT,axis=1)) for i in range(0,len(w),192)]
    return tuple(np.concatenate(v) for v in zip(*pieces))


def peaks(pcm):
    hz,mag,_=extract(pcm)
    return hz,mag


def labels(pcm):
    hz,_,ratio=extract(pcm)
    occ=np.zeros((len(hz),NB),'f4')
    strength=np.zeros_like(occ)
    row,which=np.nonzero(hz)
    note=np.clip(np.rint(69+12*np.log2(hz[row,which]/440)).astype(int)-65,0,NB-1)
    occ[row,note]=1
    strength[row,note]=ratio[row,which]
    return np.column_stack([occ,strength])


def features(words,frequency):
    native=period.design(words)[0]
    q=GRID[None,:]/frequency[:,None]
    near=np.maximum(1,np.rint(q))
    harmonic=np.exp(-.5*(1200*np.log2(q/near)/45)**2)
    context=uniform_filter1d(words[:,period.VISIBLE].astype(float),5,axis=0,mode='nearest')
    return np.column_stack([native,np.log2(frequency),harmonic,context]).astype('f4')


def select(prob,ratio,prior):
    p=convolve1d(prob,np.array([.25,.5,.25]),axis=0,mode='nearest')
    amp=convolve1d(ratio,np.array([.25,.5,.25]),axis=0,mode='nearest')
    usable=(p>=.15)&(p>=1.25*prior)
    level=np.zeros_like(p)
    row=np.arange(len(p))
    for _ in range(3):
        got=np.argmax(np.where(usable,p,-1),axis=1)
        use=usable.any(axis=1)
        level[row[use],got[use]]=np.sqrt(p[row[use],got[use]])*amp[row[use],got[use]]
        usable&=abs(np.arange(NB)-got[:,None])>=2
    return level


def render(base,level):
    """Restore broadband energy in fixed four-semitone bands after adding sinusoids."""
    n=len(level)
    w=windows(base)
    if len(w)!=n:
        raise ValueError('Wave/partial clocks differ')
    local=np.empty((n,NB))
    for i in range(0,n,128):
        z=abs(np.fft.rfft(w[i:i+128]*WINDOW,NFFT,axis=1))**2
        local[i:i+128]=EQUIVALENT*np.sqrt(np.column_stack([z[:,ix].sum(axis=1) for ix in ENERGY]))
    time=np.arange(len(base))
    centers=320+HOP*np.arange(n)
    partial=np.zeros(len(base))
    for k,f in enumerate(GRID):
        amount=level[:,k]*local[:,k]
        if np.any(amount):
            partial+=np.interp(time,centers,amount)*np.cos((2*np.pi*f/SR)*time)
    hw=windows(partial)
    bins=np.fft.rfftfreq(SIZE,1/SR)
    band=np.floor((69+12*np.log2(np.maximum(1,bins)/440)-64.5)/4).astype(int)
    valid=(bins>=350)&(bins<=2000)
    groups=[np.flatnonzero(valid&(band==b)) for b in np.unique(band[valid])]
    taper=np.clip((bins-350)/50,0,1)*np.clip((2000-bins)/200,0,1)
    y=np.zeros(len(base)+2*PAD)
    norm=np.zeros_like(y)
    for i,(b,h) in enumerate(zip(w,hw)):
        ref=np.fft.rfft(b*WINDOW)
        add=np.fft.rfft(h*WINDOW)
        out=ref.copy()
        for ix in groups:
            mixed=ref[ix]+add[ix]
            gain=np.linalg.norm(ref[ix])/max(np.linalg.norm(mixed),1.e-20)
            out[ix]=ref[ix]+taper[ix]*(gain*mixed-ref[ix])
        sl=slice(HOP*i,HOP*i+SIZE)
        y[sl]+=WINDOW*np.fft.irfft(out)
        norm[sl]+=WINDOW**2
    signed=np.rint(y[PAD:-PAD]/norm[PAD:-PAD])
    return np.clip(signed,-32768,32767).astype('<i2'),int(np.sum((signed<-32768)|(signed>32767)))
