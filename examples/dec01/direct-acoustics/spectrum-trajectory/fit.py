"""Fit donor-only cepstral trajectory regressions and calibrate their dynamic variances."""
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy import fft,linalg
from scipy.signal import resample_poly
from scipy.io import wavfile
from sklearn.mixture import GaussianMixture
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
AC = HERE.parent
ROOT = AC.parents[2]
WORK = ROOT/'work/dec02-spectrum/spectrum-trajectory'
MODEL = WORK/'trajectory.npz'
PROTO = 'e9c24a540b595ea88e26e84b8af93bdb33a4b4e2c39d2ca30cd10176ec13f0c7'
DPROTO = '8726cfbd0c9a748013ad8e2e69020495040a0c2ab5d59f92d798df1c834c5166'
prior_path = AC/'neural-vocoder/render.py'
if sha256(prior_path.read_bytes()).hexdigest()!='dfe28c073beb058fe8bbd544afb275f90b6eec0bb4d68ea5fe11df9c9be5c544':
    raise ValueError('different fixed vocoder implementation')
spec = spec_from_file_location('trajectory_vocos',prior_path)
v = module_from_spec(spec)
spec.loader.exec_module(v)
sys.path.insert(0,str(AC/'speech-generalization'))
from physical_features import DIRECT,physical_features


def mel(pcm):
    source = resample_poly(pcm.astype(float)/32768.,3,4)
    return np.log(np.maximum(np.abs(v.transform(source)).astype('f4')@v.filterbank(),1e-7))


def cepstra(mels):
    return fft.dct(mels.astype(float),type=2,axis=1,norm='ortho')[:,:24]


def design(words,coeff):
    if words.dtype!=np.uint8 or words.ndim!=2 or words.shape[1]!=33 or np.any(words[:,~DIRECT]):
        raise ValueError('hypotheses require exactly the projected speech fields')
    physical = physical_features(words,np.broadcast_to(DIRECT,words.shape))[:,198:]
    if physical.shape[1]!=117:
        raise ValueError('physical feature definition differs')
    i = np.arange(len(coeff))
    def offset(d):
        return coeff[np.clip(i+d,0,len(i)-1)]
    loc = i*256
    s = np.clip(loc//480,0,len(words)-1)
    before,after = np.maximum(s-1,0),np.minimum(s+1,len(words)-1)
    angle = 2*np.pi*(loc%480)/480
    return np.column_stack((coeff,(offset(3)-offset(-3))*.5,(offset(9)-offset(-9))*.5,
                            physical[s],(physical[before]+physical[after])*.5,np.sin(angle),np.cos(angle))).astype('f4')


def triplet(y):
    velocity = np.diff(y,axis=0,append=y[-1:])
    acceleration = np.zeros_like(y)
    acceleration[1:-1] = np.diff(y,n=2,axis=0)
    return np.column_stack((y,velocity,acceleration)).astype('f4')


def donor(row):
    def file(key):
        x=row[key]
        return v.checked(ROOT/x['path'],x['sha256'])
    words=np.load(file('words'),allow_pickle=False)
    rate,source=wavfile.read(file('waveform'))
    stock=np.fromfile(file('stock'),'<i2')
    if words.shape!=(6000,33) or rate!=32000 or source.dtype!=np.int16 or source.shape!=stock.shape or len(source)!=6000*640:
        raise ValueError('incorrect registered donor cut')
    base=cepstra(mel(source))
    x=design(words,base)
    y=triplet(cepstra(mel(stock))-base)
    t=np.arange(len(x))*256/24000
    train=np.flatnonzero((t>=.25)&(t<99.75))[::3]
    calibration=np.flatnonzero((t>=100.25)&(t<119.75))[::4]
    return x[train],y[train],x[calibration],y[calibration]


def standard(x,m):
    return np.clip((x-m['mean'])/m['scale'],-6,6)


def mixture(z,m):
    gate=z[:,:12]
    means,cov=m['mix_mean'],m['mix_var']
    norm=np.log(m['mix_weights'])-.5*np.sum(np.log(cov),axis=1)
    logits=np.column_stack([w-.5*np.sum((gate-a)**2/c,axis=1) for w,a,c in zip(norm,means,cov,strict=True)])
    comp=np.argpartition(logits,-3,axis=1)[:,-3:]
    local=np.take_along_axis(logits,comp,axis=1)
    prob=np.exp(local-local.max(axis=1,keepdims=True))
    return comp,prob/prob.sum(axis=1,keepdims=True)


def axes(z,m):
    return np.column_stack((((z-m['center'])@m['axes'])/m['rms'],np.ones(len(z))))


def predictions(x,m):
    z=standard(x,m)
    comp,prob=mixture(z,m)
    features=axes(z,m)
    result=np.zeros((len(x),72))
    for i,coef in enumerate(m['coef']):
        r,k=np.nonzero(comp==i)
        if len(r):
            result[r]+=prob[r,k,None]*(features[r]@coef)
    return result


def fit():
    v.checked(HERE/'protocol.md',PROTO)
    v.checked(HERE/'donor-protocol.md',DPROTO)
    donor_file=WORK/'donors/manifest.json'
    donors=v.read(donor_file)
    if donors['protocol_sha256']!=DPROTO or len(donors['sources'])!=16:
        raise ValueError('unexpected training cohort')
    keep=[donor(v) for v in donors['sources'].values()]
    nt = [len(r[0]) for r in keep]
    if len(set(nt))!=1:
        raise ValueError('inequally weighted donors')
    x,y,xc,yc=(np.concatenate(col) for col in zip(*keep,strict=True))
    del keep
    m = dict(mean=x.mean(axis=0,dtype=float),scale=np.maximum(x.std(axis=0,dtype=float),.05))
    z=standard(x,m)
    center=z.mean(axis=0)
    cov=(z-center).T@(z-center)/len(z)
    vals,vec=linalg.eigh(cov,subset_by_index=(len(center)-64,len(center)-1))
    m.update(center=center,axes=vec[:,::-1],rms=np.maximum(np.sqrt(vals[::-1]),.1))
    g=GaussianMixture(20,covariance_type='diag',reg_covar=.03,n_init=1,max_iter=40,random_state=2026120275)
    g.fit(z[::3,:12])
    m.update(mix_weights=g.weights_,mix_mean=g.means_,mix_var=g.covariances_)
    comp,prob=mixture(z,m)
    features=axes(z,m)
    coef=[];masses=[]
    for i in range(20):
        idx,col=np.nonzero(comp==i)
        mass=prob[idx,col]
        a=features[idx]
        gram=a.T@(a*mass[:,None])
        gram.flat[::len(gram)+1]+=.035*mass.sum()
        gram[-1,-1]-=.035*mass.sum()
        rhs=a.T@(y[idx]*mass[:,None])
        coef.append(linalg.solve(gram,rhs,assume_a='pos'))
        masses.append(float(mass.sum()))
    m['coef']=np.array(coef)
    err=(predictions(xc,m)-yc)**2
    m['variance']=np.maximum(.001,err.mean(axis=0)).reshape(3,24)
    with MODEL.open('xb') as f:
        np.savez_compressed(f,**m)
    v.write(WORK/'fit.json',dict(protocol_sha256=PROTO,source_sha256=v.digest(Path(__file__)),donors_sha256=v.digest(donor_file),
        weights_sha256=v.digest(MODEL),training_hops=len(x),calibration_hops=len(xc),donor_speakers=list(donors['sources']),
        per_speaker_fit_rows=nt,mixture_converged=bool(g.converged_),em_iterations=int(g.n_iter_),component_masses=masses,
        calibration_mse=m['variance'].tolist(),features=x.shape[1],projected=64))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        fit()
