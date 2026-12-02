"""Analytic loss through the music vocoder and the registered low-band scoring FFT."""
import numpy as np
from scipy.signal.windows import hann

HOP=640
WIDTH=2*HOP
N_BANDS=32
MEL=2595*np.log10(1+np.fft.rfftfreq(WIDTH,1/32000)/700)
edges=np.linspace(MEL[0],MEL[-1],N_BANDS+1)
CENTERS=(edges[:-1]+edges[1:])/2
INTERP=np.column_stack([np.interp(MEL,CENTERS,e) for e in np.eye(N_BANDS)])
SYNTH_WINDOW=np.sqrt(hann(WIDTH,sym=False))
SCORE_WINDOW=np.hanning(HOP)
FREQ=np.fft.rfftfreq(HOP,1/32000)
LOW=(FREQ>=50)&(FREQ<8000)
SCORE_ADJOINT=np.full(HOP//2+1,.5)
SCORE_ADJOINT[[0,-1]]=1.
SYNTH_ADJOINT=np.full(WIDTH//2+1,2/WIDTH)
SYNTH_ADJOINT[[0,-1]]=1/WIDTH
DB=20/np.log(10)


def phases(shape,random):
    angle=random.uniform(-np.pi,np.pi,(*shape,WIDTH//2+1))
    angle[...,[0,-1]]=np.where(angle[...,[0,-1]]>=0,0.,np.pi)
    return np.exp(1j*angle)


def overlap(frames):
    batch,n,_=frames.shape
    out=np.zeros((batch,(n+1)*HOP))
    out[:,:n*HOP]+=frames[:,:,:HOP].reshape(batch,-1)
    out[:,HOP:]+=frames[:,:,HOP:].reshape(batch,-1)
    norm=np.empty((n+1)*HOP)
    norm[:HOP]=SYNTH_WINDOW[:HOP]**2
    norm[-HOP:]=SYNTH_WINDOW[HOP:]**2
    norm[HOP:-HOP]=np.tile(SYNTH_WINDOW[:HOP]**2+SYNTH_WINDOW[HOP:]**2,n-1)
    return (out[:,HOP//2:HOP//2+n*HOP]/norm[None,HOP//2:HOP//2+n*HOP]).reshape(batch,n,HOP),norm


def reference(pcm):
    pcm=pcm.astype(np.float64)
    return DB*np.log1p(abs(np.fft.rfft(pcm*SCORE_WINDOW))[...,LOW]), np.mean(pcm**2,axis=-1)>(32768*10**(-60/20))**2


def loss_gradient(bands,mel_target,phase,ref_db,active):
    """Mean active 20 ms LSD plus registered anchor and its log-band derivative."""
    residual=bands-mel_target
    anchor=.15*np.mean(residual**2)
    anchor_grad=(.30/residual.size)*residual
    amp=np.exp(bands @ INTERP.T)
    synthesis=np.fft.irfft(amp*phase,n=WIDTH)*SYNTH_WINDOW
    wave,norm=overlap(synthesis)
    inner=wave[:,1:-1]
    raw=np.clip(inner,-32768,32767)
    z=np.fft.rfft(raw*SCORE_WINDOW)[...,LOW]
    mag=np.abs(z)
    e=DB*np.log1p(mag)-ref_db[:,1:-1]
    err=np.sqrt(np.mean(e**2,axis=-1)+1e-8)
    valid=active[:,1:-1]
    if not np.any(valid):
        return float(anchor),anchor_grad
    value=err[valid].mean()
    g=e*valid[...,None]/(valid.sum()*e.shape[-1]*err[...,None])
    gmag=g*DB/(1+mag)
    grad_z=np.zeros((*z.shape[:-1],HOP//2+1),np.complex128)
    grad_z[...,LOW]=gmag*z/np.maximum(mag,1e-12)
    grad_inner=HOP*np.fft.irfft(grad_z*SCORE_ADJOINT,n=HOP)*SCORE_WINDOW
    grad_inner *= (inner>=-32768)&(inner<=32767)
    batch,n,_=bands.shape
    grad_buffer=np.zeros((batch,(n+1)*HOP),np.float64)
    offset=3*HOP//2
    count=(n-2)*HOP
    grad_buffer[:,offset:offset+count]=grad_inner.reshape(batch,-1)/norm[None,offset:offset+count]
    grad_frames=np.concatenate((grad_buffer[:,:n*HOP].reshape(batch,n,HOP),
                                grad_buffer[:,HOP:].reshape(batch,n,HOP)),axis=-1)
    grad_spec=np.fft.rfft(grad_frames*SYNTH_WINDOW)
    grad_magnitude=np.real(grad_spec*np.conj(phase))*SYNTH_ADJOINT
    grad_b=(grad_magnitude*amp) @ INTERP
    return float(value+anchor),grad_b.astype(bands.dtype)+anchor_grad


def check():
    random=np.random.default_rng(62418)
    b=random.normal(11.2,.45,(2,7,32))
    label=random.normal(11,.7,b.shape)
    phase=phases(b.shape[:2],random)
    ref=random.normal(0,4000,(2,7,HOP))
    ref[1,:2]=0
    reference_db,active=reference(ref)
    args=(label,phase,reference_db,active)
    value,grad=loss_gradient(b,*args)
    rel=[]
    for _ in range(10):
        v=random.normal(size=b.shape)
        eps=1e-6
        fd=(loss_gradient(b+eps*v,*args)[0]-loss_gradient(b-eps*v,*args)[0])/(2*eps)
        analytic=np.sum(v*grad)
        rel.append(float(abs(fd-analytic)/max(1e-6,abs(analytic))))
    if max(rel)>1e-5 or not np.isfinite(value):
        raise ValueError(f'gradient mismatch {rel}')
    return dict(directions=len(rel),maximum_relative_error=max(rel))


if __name__=='__main__':
    print(check())
