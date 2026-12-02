"""Low-band harmonic amplitude reconstruction using the phase of the received-only signed carrier."""
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import firwin, oaconvolve
from scipy.signal.windows import hann

HOP = 640
N = 2560
FFT = 4096
FS = 32000
W = hann(N,sym=False)
T = (np.arange(N)-N//2)/FS
NOTES = np.arange(28,66)
FREQ = 440*2**((NOTES-69)/12)
MULT = np.arange(1,5)
BINS = np.fft.rfftfreq(FFT,1/FS)
BASIS = np.exp(2j*np.pi*FREQ[:,None,None]*MULT[None,:,None]*T[None,None,:])
FIR = firwin(1025,[35,350],fs=FS,pass_zero=False)


def frames(pcm):
    flat = np.asarray(pcm,float).ravel()
    assert len(flat)%HOP==0
    side = (N-HOP)//2
    return np.lib.stride_tricks.sliding_window_view(np.pad(flat,(side,side)),N)[::HOP]


def bands(pcm,cuts):
    f = frames(pcm)
    out = np.empty((len(f),len(cuts)))
    for i in range(0,len(f),200):
        X = np.fft.rfft(f[i:i+200]*W,n=FFT,axis=1)
        power = 2*np.abs(X)**2/(FFT*np.sum(W*W))
        for col,(lo,hi) in enumerate(cuts):
            out[i:i+len(power),col] = np.sqrt(power[:,(BINS>=lo)&(BINS<hi)].sum(1))
    return out


def coefficients(pcm,hz):
    f = frames(pcm)
    ids = np.clip(np.rint(69+12*np.log2(hz/440)).astype(int)-NOTES[0],0,len(NOTES)-1)
    coeff = np.empty((len(f),4),complex)
    for index in np.unique(ids):
        where = np.flatnonzero(ids==index)
        for at in range(0,len(where),200):
            pos = where[at:at+200]
            coeff[pos] = (f[pos]*W) @ BASIS[index].conj().T * (2/W.sum())
    return ids,coeff


def features(pcm,words,hz):
    idx,coef = coefficients(pcm,hz)
    rms = bands(pcm,[(35,350),(35,90),(90,180),(180,350),(350,1500)])
    ratios = np.clip(abs(coef)/np.maximum(1,rms[:,:1]),0,2)
    levels = np.log1p(rms)
    midi = idx+NOTES[0]
    mode = words[:,0]
    flags = np.where((mode&252)==252,(words[:,6]>>3)&3,0)
    local = np.column_stack([ratios,levels,midi,np.r_[0,np.abs(np.diff(midi))],
                             (mode>>3)/31, np.eye(4)[flags]])
    return np.column_stack([local,uniform_filter1d(local,11,axis=0,mode="nearest")]),rms[:,0],idx,coef


def targets(stem,mix,hz):
    _,v = coefficients(stem,hz)
    scale = bands(mix,[(35,350)])
    return np.clip(abs(v)/np.maximum(1,scale),0,2)


def correction(pcm,words,hz,model):
    pcm = pcm.ravel()
    x,rms,ids,phase = features(pcm,words,hz)
    amp = np.clip((x-model["mean"])/model["sd"] @ model["coef"]+model["target_mean"],0.,1.5)*rms[:,None]
    fade = np.clip((350-FREQ[ids,None]*MULT)/70,0,1)
    amp *= fade
    power = np.sqrt(.5*np.sum(amp**2,axis=1))
    amp *= np.minimum(1,rms/np.maximum(1e-10,power))[:,None]
    unit = np.divide(phase,abs(phase),out=np.zeros_like(phase),where=abs(phase)>1e-10)
    n = len(pcm)
    side = (N-HOP)//2
    out,weight = np.zeros(n+2*side),np.zeros(n+2*side)
    for i,(idx,amplitudes,phases) in enumerate(zip(ids,amp,unit,strict=True)):
        sl = slice(i*HOP,i*HOP+N)
        out[sl] += W*np.real((amplitudes*phases) @ BASIS[idx])
        weight[sl] += W
    tone = out[side:side+n]/weight[side:side+n]
    change = oaconvolve(tone-pcm,FIR,mode="same")
    size = min(HOP//2,n//2)
    taper = np.sin(np.linspace(0,np.pi/2,size))**2
    change[:size] *= taper
    change[-size:] *= taper[::-1]
    return change


def render(pcm,change,gain):
    x = np.rint(pcm.ravel()+change*gain)
    clips = int(((x<-32768)|(x>32767)).sum())
    return np.clip(x,-32768,32767).astype("<i2").reshape(-1,HOP),clips


def errors(pcm,truth):
    # Broadband uses the published one-word 20 ms metric. The low band
    # retains 80 ms resolution on exactly the same native centre clock.
    estimate = pcm.reshape(-1,HOP)
    ref = truth.reshape(-1,HOP)
    mask = (ref.astype(float)**2).mean(1)>(32768*.001)**2
    def band_error(y,ref,window,select):
        out = []
        for i in range(0,len(ref),300):
            b = slice(i,i+300)
            a = 20*np.log10(1+abs(np.fft.rfft(y[b]*window,axis=1)[:,select]))
            r = 20*np.log10(1+abs(np.fft.rfft(ref[b]*window,axis=1)[:,select]))
            out.extend(np.sqrt(np.mean((a-r)**2,axis=1)))
        return np.asarray(out)
    full=band_error(estimate,ref,np.hanning(HOP),slice(1,160))
    low=band_error(frames(pcm),frames(truth),W,slice(4,28))
    return dict(full=full,low=low,mask=mask)
