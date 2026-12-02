"""Direct-field spectral filter and differentiable clean-speech posterior loss."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import convolve1d
from scipy.special import expit, softmax

HERE = Path(__file__).resolve().parent
AC = HERE.parent
spec = spec_from_file_location('calibrated_unit_waveform', AC/'acoustic-unit-sequence/model.py')
h = module_from_spec(spec)
spec.loader.exec_module(h)
sys.path.insert(0, str(AC/'speech-generalization'))
from physical_features import physical_features

WORK = h.FIELD/'acoustic-posterior'
PROTOCOL = '23320420feda04932207ac27d5f008f1791e313dc6b9231ad22a5b0568ca52a1'
DONOR_PROTOCOL = '5576a96d17cee0e4fd83649c7d583e45be45d0387f2adcbf05240f632ad441a5'
NAMES = ('s01','s03','s06','s08','s12','s13','s16','s18','s21','s23','s26','s28','s31','s33','s37','s38')
PROBE_OFFSETS = np.array([-4,-2,0,2,4])
SPLITS = (slice(0,19),slice(19,40),slice(40,68))


def inputs(words, pcm):
    coeff = h.analyze(pcm)
    if len(coeff) != len(words):
        raise ValueError('Mismatched received word and carrier clocks')
    obs = physical_features(words, np.broadcast_to(h.categories.DIRECT, words.shape))[:,198:]
    idx = np.arange(len(words))
    def shift(offset):
        return np.clip(idx+offset, 0, len(words)-1)
    rng = np.random.default_rng(2026120331)
    code = h.labels(words)
    embedding = np.zeros((len(words), 48), dtype='f4')
    all_categories = np.column_stack((words[:,0], code))
    for j, count in enumerate((256, *h.CARDINALITIES)):
        table = rng.standard_normal((count,48)).astype('f4')
        labels = all_categories[:,j]
        valid = labels >= 0
        embedding[valid] += table[labels[valid]]
    embedding /= np.sqrt(43)
    x = np.column_stack((*[coeff[shift(j)] for j in (-4,-1,0,1,4)], obs,
                        (obs[shift(-1)] + obs[shift(1)]) * .5, embedding))
    return x.astype('f4'), coeff


def teacher_values(post, log_odds):
    # One independently reset block/segment at a time, including its terminal word.
    post=np.concatenate((post, post[-1:]))
    conf=.15 + .85*expit(np.r_[log_odds,log_odds[-1]])
    weights=np.array([1.,2.,3.,2.,1.])/9.
    blurred=convolve1d(conf, weights, mode='nearest')
    p=convolve1d(post*conf[:,None], weights, axis=0, mode='nearest')/blurred[:,None]
    if not all(np.allclose(p[:,q].sum(axis=1),1.,atol=2e-6) for q in SPLITS):
        raise ValueError('Confidence-weighted family probabilities are not normalized')
    return p.astype('f4'),blurred.astype('f4')


def initial(n, out, seed, zero_output):
    rng=np.random.default_rng(seed)
    def glorot(a,b):
        limit=np.sqrt(6./(a+b))
        return rng.uniform(-limit,limit,(a,b)).astype('f4')
    return dict(w1=glorot(n,96), b1=np.zeros(96,'f4'),
                w2=np.zeros((96,out),'f4') if zero_output else glorot(96,out), b2=np.zeros(out,'f4'))


def feed(x,m):
    hidden=np.tanh(x @ m['w1'] + m['b1'])
    return hidden, hidden @ m['w2'] + m['b2']


def back(x,hidden,m,dy):
    dz=(dy @ m['w2'].T) * (1-hidden**2)
    return dict(w2=hidden.T @ dy,b2=dy.sum(0),w1=x.T @ dz,b1=dz.sum(0)), dz


def soft_loss(logits,target,confidence):
    w=confidence / (3*confidence.sum())
    dy=np.empty_like(logits)
    value=0.
    for group in SPLITS:
        p=softmax(logits[:,group],axis=1)
        q=target[:,group]
        dy[:,group]=(p-q)*w[:,None]
        value+=np.sum(w[:,None]*q*(np.log(np.maximum(q,1e-30))-np.log(np.maximum(p,1e-30))))
    return float(value),dy


class Adam:
    def __init__(self, weights, rate):
        self.weights=weights
        self.rate=rate
        self.steps=0
        self.mean={k:np.zeros_like(v) for k,v in weights.items()}
        self.square={k:np.zeros_like(v) for k,v in weights.items()}

    def update(self, gradient):
        self.steps+=1
        for key,p in self.weights.items():
            g=gradient[key]
            self.mean[key]*=.9
            self.mean[key]+=.1*g
            self.square[key]*=.999
            self.square[key]+=.001*g*g
            p-=self.rate*(self.mean[key]/(1-.9**self.steps))/(np.sqrt(self.square[key]/(1-.999**self.steps))+1e-8)


def probe_step(features,labels,confidence,probe):
    hidden,logits=feed(features,probe)
    value,dy=soft_loss(logits,labels,confidence)
    grad,_=back(features,hidden,probe,dy)
    return value,grad


def receiver_step(x,base,truth,target,confidence,weights,probe,aux_weight):
    # x spans four additional true context words on both sides of each 32-word crop.
    n,t,d = x.shape
    flat=x.reshape(n*t,d)
    hidden, output=feed(flat,weights)
    squash=np.tanh(output)
    combined=base.copy()
    combined[:,:,1:] += 3*squash.reshape(n,t,23)
    center=combined[:,4:-4]
    err=center[:,:,1:] - truth[:,:,1:]
    delta=np.diff(err, axis=1)
    loss=float(np.mean(err**2)+.4*np.mean(delta**2))
    derivative=np.zeros_like(combined)
    derivative[:,4:-4,1:]+=2*err/err.size
    diff_grad=.8*delta/delta.size
    derivative[:,5:-4,1:]+=diff_grad
    derivative[:,4:-5,1:]-=diff_grad
    if aux_weight:
        sliced=np.stack([combined[:,4+k:t-4+k] if k!=4 else combined[:,8:t] for k in PROBE_OFFSETS],axis=2)
        p_in=sliced.reshape(-1,120)
        clipped=np.clip(p_in,-5,5)
        ph,logits=feed(clipped,probe)
        kl,dlog=soft_loss(logits,target.reshape(-1,68),confidence.reshape(-1))
        loss+=aux_weight*kl
        dz=(dlog @ probe['w2'].T)*(1-ph**2)
        dx=(dz @ probe['w1'].T)*((p_in>=-5)&(p_in<=5))*aux_weight
        dx=dx.reshape(n,t-8,5,24)
        for j,k in enumerate(PROBE_OFFSETS):
            derivative[:,4+k:t-4+k,:]+=dx[:,:,j,:]
    dshape=3*derivative[:,:,1:].reshape(n*t,23)*(1-squash**2)
    grad,_=back(flat,hidden,weights,dshape)
    return loss,grad


def fit_correction(x, norm, weights):
    result=np.zeros((len(x),24),dtype='f4')
    for a in range(0,len(x),2048):
        rows=slice(a,a+2048)
        feature=np.clip((x[rows]-norm['xmean'])/norm['xsd'], -5,5)
        _,out=feed(feature,weights)
        result[rows,1:]=3*np.tanh(out)*norm['tsd'][1:]
    return result


def gradient_check():
    rng=np.random.default_rng(2026120338)
    n,t,d=2,16,7
    x=rng.normal(size=(n,t,d));base=rng.normal(size=(n,t,24));target=rng.normal(size=(n,t-8,24))
    posterior=rng.uniform(size=(n,t-8,68));confidence=rng.uniform(.15,1,(n,t-8))
    for q in SPLITS:
        posterior[:,:,q]/=posterior[:,:,q].sum(axis=2,keepdims=True)
    weights={k:v.astype(float) for k,v in initial(d,23,1234,False).items()}
    probe={k:v.astype(float) for k,v in initial(120,68,321,False).items()}
    args=(x,base,target,posterior,confidence,weights,probe,.35)
    _,g=receiver_step(*args)
    checks=[]
    for k,A in weights.items():
        direction=rng.normal(size=A.shape)
        direction/=np.linalg.norm(direction)
        backup=A.copy()
        A[:]=backup+1e-5*direction
        above=receiver_step(*args)[0]
        A[:]=backup-1e-5*direction
        below=receiver_step(*args)[0]
        A[:]=backup
        numeric=(above-below)/2e-5
        exact=float(np.sum(g[k]*direction))
        checks.append(abs(numeric-exact))
    if max(checks)>1e-7:
        raise ValueError(f'Incorrect integrated gradient {checks}')
    return checks
