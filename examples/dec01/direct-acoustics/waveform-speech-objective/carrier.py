"""Forward and adjoint of the registered normalized pulse/noise band renderer."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'intelligibility-training'))
import render_score as published

fusion=published.fusion
WIDTH,HOP=1280,640
WINDOW=fusion.spectral.WINDOW
INTERP=np.column_stack([np.interp(fusion.spectral.BIN_MEL,fusion.spectral.CENTERS,row) for row in np.eye(32)])
SYNTH_GRAD=np.full(WIDTH//2+1,2/WIDTH)
SYNTH_GRAD[[0,-1]]=1/WIDTH


class PulseBlock:
    """One 80-word core, two guard words and a complete 40ms carrier window per word."""
    def __init__(self, extended_carrier, eligible, fold, absolute_first):
        self.n=len(eligible)
        if len(extended_carrier)!=(self.n+1)*HOP or self.n<3:
            raise ValueError('carrier needs one half-hop outside each end of the guarded band block')
        windows=np.lib.stride_tricks.sliding_window_view(extended_carrier,WIDTH)[::HOP]
        spec=np.fft.rfft(windows*WINDOW)
        amp=np.abs(spec)
        peak=amp.max(axis=1)
        rng=np.random.default_rng([20261202,fold])
        rng.bit_generator.advance(absolute_first*(WIDTH//2+1))
        angles=rng.uniform(-np.pi,np.pi,spec.shape)
        angles[:,[0,-1]]=np.where(angles[:,[0,-1]]>=0,0.,np.pi)
        self.phasor=np.exp(1j*angles)
        self.normalized=[]
        for bins in fusion.STUDIED:
            power=np.mean(amp[:,bins]**2,axis=1)
            selected=np.flatnonzero(eligible & (power>(1e-8*peak)**2) & (power>0))
            if len(selected):
                where=np.ix_(selected,bins)
                coefficients=spec[where]/np.sqrt(power[selected,None])
                self.normalized.append((where,coefficients))
        self.norm=np.zeros((self.n+1)*HOP)
        for j in range(self.n):
            self.norm[j*HOP:j*HOP+WIDTH]+=WINDOW**2
        # Parent synthesis removes half a hop. Discard both 20 ms guard words as well.
        self.center=slice(3*HOP//2,(2*self.n-1)*HOP//2)

    def forward(self, bands):
        amp=np.exp(bands @ INTERP.T)
        spectrum=amp*self.phasor
        for where,coefficient in self.normalized:
            requested=np.sqrt(np.mean(amp[where]**2,axis=1))
            spectrum[where]=coefficient*requested[:,None]
        frames=np.fft.irfft(spectrum,n=WIDTH)*WINDOW
        summed=np.zeros_like(self.norm)
        summed[:-HOP]+=frames[:,:HOP].ravel()
        summed[HOP:]+=frames[:,HOP:].ravel()
        return summed[self.center]/self.norm[self.center],amp

    def backward(self, grad_wave, amp):
        full=np.zeros_like(self.norm)
        full[self.center]=grad_wave/self.norm[self.center]
        frames=np.lib.stride_tricks.sliding_window_view(full,WIDTH)[::HOP]
        grad_z=np.fft.rfft(frames*WINDOW)*SYNTH_GRAD
        da=np.real(grad_z*self.phasor.conj())
        for where,coefficient in self.normalized:
            a=amp[where]
            power_root=np.sqrt(np.mean(a**2,axis=1))
            scale=np.sum((grad_z[where]*coefficient.conj()).real,axis=1)/(a.shape[1]*power_root)
            da[where]=a*scale[:,None]
        return (da*amp) @ INTERP


def check():
    from estoi import Estoi
    random=np.random.default_rng(80745)
    n=99
    carrier=random.normal(size=n*HOP)
    eligible=random.random(n)>.35
    words=random.normal(12.15,.6,(n,32))
    # The parent rendering is unchanged, with phase RNG advanced from source word zero.
    left,right=7,89
    model=PulseBlock(carrier[left*HOP-HOP//2:right*HOP+HOP//2],eligible[left:right],0,left)
    reference_wave=fusion.synthesize(words,carrier,eligible,0)[0]['normalized'][(left+1)*HOP:(right-1)*HOP]
    core,amp=model.forward(words[left:right])
    waveform_error=float(np.max(np.abs(core-reference_wave)))
    if waveform_error>1e-8:
        raise ValueError(f'normalized carrier mismatch {waveform_error}')
    ref=(.65*reference_wave+random.normal(scale=np.std(core),size=len(core)))
    metric=Estoi(ref,2501)
    gain=2.374780462992645
    def objective(bands):
        wave,mags=model.forward(bands)
        delivered=np.clip(wave*gain,-32767,32767)
        value,grad=metric.score_gradient(delivered)
        return value,model.backward(grad*gain*(abs(wave*gain)<32767),mags)
    value,grad=objective(words[left:right])
    np.random.seed(2501)
    independent=published.causal.stoi(ref,np.clip(reference_wave*gain,-32767,32767),32000,extended=True)
    relative=[]
    for _ in range(8):
        v=random.normal(size=grad.shape)
        v[:,19:]=0
        eps=1e-5
        hi=objective(words[left:right]+eps*v)[0]
        lo=objective(words[left:right]-eps*v)[0]
        analytic=float(np.sum(grad*v))
        relative.append(float(abs((hi-lo)/(2*eps)-analytic)/max(1e-6,abs(analytic))))
    if abs(value-independent)>1e-9 or max(relative)>1e-4:
        raise ValueError(f'waveform objective mismatch: {value-independent}, {relative}')
    return dict(maximum_abs_waveform_sample_error=waveform_error,estoi=value,pystoi_estoi=float(independent),
                corrected_band_directions=len(relative),directional_relative_errors=relative,
                normalized_carrier_entries=int(sum(w[0].size*w[1].size for w,c in model.normalized)),
                raw_saturation_count=int((abs(core*gain)>32767).sum()))


if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    measured=check()
    with args.output.open('x') as target:
        json.dump(measured,target,indent=2,allow_nan=False)
        target.write('\n')
