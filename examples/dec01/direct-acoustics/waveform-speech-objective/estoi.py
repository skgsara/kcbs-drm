"""Analytic gradient of the seeded pystoi 0.4.1 extended score from 32 kHz samples."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import warnings

import numpy as np
from pystoi import stoi, utils
from pystoi.stoi import DYN_RANGE, FS, N, NFFT, N_FRAME, OBM
from scipy.signal import resample_poly

HOP=N_FRAME//2
WINDOW=np.hanning(N_FRAME+2)[1:-1]
RESAMPLE=utils._resample_window_oct(5,16)
RESAMPLE=RESAMPLE/RESAMPLE.sum()
FFT_WEIGHTS=np.full(NFFT//2+1,.5)
FFT_WEIGHTS[[0,-1]]=1


def resample(wave):
    return resample_poly(wave,5,16,window=RESAMPLE)


def resample_adjoint(gradient, n):
    # The symmetric FIR step is h[L + 16*k - 5*j] times the forward up factor.
    # Exchanging j/k therefore swaps up/down, then swaps their amplitude factors.
    out=resample_poly(gradient,16,5,window=RESAMPLE)
    return (5/16)*out[:n]


def frames(x):
    # The reference implementation excludes a window that ends exactly at len(x).
    if len(x)<=N_FRAME:
        return np.empty((0,N_FRAME),float)
    return np.lib.stride_tricks.sliding_window_view(x[:-1],N_FRAME)[::HOP]


def overlap(x, length):
    result=np.zeros(length,float)
    n=len(x)*HOP
    result[:n]+=x[:,:HOP].ravel()
    result[HOP:HOP+n]+=x[:,HOP:].ravel()
    return result


def normalize(values, jitter, axis):
    perturbed=values+jitter
    centered=perturbed-perturbed.mean(axis=axis,keepdims=True)
    norm=np.sqrt(np.sum(centered*centered,axis=axis,keepdims=True))
    if np.any(norm==0):
        raise ValueError('degenerate seeded eSTOI normalization')
    return centered/norm,norm


def normalization_adjoint(g, unit, norm, axis):
    centered=(g-unit*np.sum(unit*g,axis=axis,keepdims=True))/norm
    return centered-centered.mean(axis=axis,keepdims=True)


class Estoi:
    """A fixed-reference, fixed-seed waveform metric. Both waves use signed-PCM units."""

    def __init__(self, reference_pcm, seed):
        ref=np.asarray(reference_pcm,dtype=np.float64)
        if ref.ndim!=1 or not len(ref) or not np.isfinite(ref).all():
            raise ValueError('expected one finite nonempty 32 kHz reference waveform')
        self.n=len(ref)
        x=resample(ref)
        self.resampled_length=len(x)
        energy_frames=frames(x)*WINDOW
        if not len(energy_frames):
            self.active=np.empty(0,dtype=int)
            self.usable=False
            return
        energy=20*np.log10(np.linalg.norm(energy_frames,axis=1)+utils.EPS)
        self.active=np.flatnonzero(energy.max()-DYN_RANGE-energy<0)
        self.compressed_length=(len(self.active)+1)*HOP
        self.frame_count=len(energy_frames)
        self.usable=len(self.active)-1>=N
        if not self.usable:
            return
        _,_,segments=self.analyze(x)
        rng=np.random.RandomState(seed)
        row,_=normalize(segments,utils.EPS*rng.standard_normal(segments.shape),2)
        self.target,_=normalize(row,utils.EPS*rng.standard_normal(segments.shape),1)
        # Pystoi normalizes the reference first, then draws the candidate jitters.
        self.row_noise=utils.EPS*rng.standard_normal(segments.shape)
        self.col_noise=utils.EPS*rng.standard_normal(segments.shape)

    def analyze(self, x):
        filtered=frames(x)[self.active]*WINDOW
        compact=overlap(filtered,self.compressed_length)
        spectrum=np.fft.rfft(frames(compact)*WINDOW,n=NFFT,axis=1)
        magnitude=np.sqrt((np.abs(spectrum)**2) @ OBM.T)
        sections=np.lib.stride_tricks.sliding_window_view(magnitude,N,axis=0)
        return spectrum,magnitude,sections

    def score_gradient(self, estimated_wave):
        wave=np.asarray(estimated_wave,dtype=np.float64)
        if wave.shape!=(self.n,) or not np.isfinite(wave).all():
            raise ValueError('prediction and reference must have the same finite timeline')
        if not self.usable:
            return 1e-5,np.zeros_like(wave)
        spec,tob,segments=self.analyze(resample(wave))
        row,rt=normalize(segments,self.row_noise,2)
        unit,ct=normalize(row,self.col_noise,1)
        factor=1/(len(segments)*N)
        score=float(np.sum(self.target*unit)*factor)
        g=normalization_adjoint(self.target*factor,unit,ct,1)
        g=normalization_adjoint(g,row,rt,2)
        gtob=np.zeros_like(tob)
        for t in range(N):
            gtob[t:t+len(g)]+=g[:,:,t]
        gspec=(np.divide(gtob,tob,out=np.zeros_like(tob),where=tob!=0) @ OBM)*spec
        g_window=(NFFT*np.fft.irfft(gspec*FFT_WEIGHTS,n=NFFT,axis=1)[:,:N_FRAME])*WINDOW
        g_compact=overlap(g_window,self.compressed_length)
        retained=np.lib.stride_tricks.sliding_window_view(g_compact,N_FRAME)[::HOP]*WINDOW
        original=np.zeros((self.frame_count+1,HOP))
        original[self.active]+=retained[:,:HOP]
        original[self.active+1]+=retained[:,HOP:]
        back=np.zeros(self.resampled_length)
        back[:original.size]=original.ravel()
        return score,resample_adjoint(back,self.n)


def check():
    rng=np.random.default_rng(11472)
    data=[]
    for n in (38400,40213,5123):
        t=np.arange(n)/32000
        clean=2200*(1+.8*np.cos(2*np.pi*4.25*t))*np.cos(2*np.pi*(183*t+17*t*t))
        clean+=450*rng.standard_normal(n)
        clean[(t>.30)&(t<.62)]=0
        pred=.65*clean+250*rng.standard_normal(n)
        obj=Estoi(clean,36)
        score,grad=obj.score_gradient(pred)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            np.random.seed(36)
            true=stoi(clean,pred,32000,extended=True)
        if abs(score-true)>1e-10:
            raise ValueError(f'pystoi forward mismatch {score} != {true}')
        rel=[]
        for _ in range(6):
            direction=rng.standard_normal(n)
            eps=.01
            approx=(obj.score_gradient(pred+eps*direction)[0]-obj.score_gradient(pred-eps*direction)[0])/(2*eps)
            exact=grad @ direction
            rel.append(float(abs(exact-approx)/max(1e-7,abs(approx),abs(exact))))
        if max(rel)>2e-5 or not np.isfinite(grad).all():
            raise ValueError(f'extended score waveform gradient mismatch {rel}')
        noise=rng.normal(size=n)
        v=rng.normal(size=len(resample(noise)))
        right=float(resample_adjoint(v,n)@noise)
        left=float(resample(noise)@v)
        if not np.isclose(left,right,atol=1e-10,rtol=1e-11):
            raise ValueError('resampler transpose identity failed')
        data.append(dict(samples=n,retained_silence_frames=len(obj.active),usable=bool(obj.usable),
                         pystoi_score=float(true),analytic_score=score,forward_difference=float(score-true),
                         directional_checks=len(rel),max_gradient_relative_error=max(rel),
                         resampler_transpose_inner_product_difference=left-right))
    return dict(pystoi_version=version('pystoi'),code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                reference_rate_hz=32000,metric_rate_hz=FS,reference_frames_per_segment=N,checks=data)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path)
    args=p.parse_args();result=json.dumps(check(),indent=2,allow_nan=False)+'\n'
    if args.output:
        with args.output.open('x') as f:
            f.write(result)
    else:
        print(result,end='')
