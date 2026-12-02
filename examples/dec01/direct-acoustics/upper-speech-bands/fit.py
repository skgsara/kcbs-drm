"""Train two fixed-capacity corrections at the upper edge of the speech-intelligibility spectrum."""
from copy import copy
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'waveform-multispeaker'))
import fit_adapter as prior

data, original = prior.data, prior.original
WORK = data.SPECTRUM/'upper-speech-bands'
PROTOCOL = '35ef312a3c7dc9959227621a85698d0cdb5b76a52f4c64e0f9933e8ee78efbf4'
CORES = '833040536e39db178b05dae05875963edb8f845c73b7d05c11ed750aec94bcd6'
SELECT = slice(18,21)


def blocks(model):
    directory = prior.WORK/'fold-0/cores'
    core = data.read(data.check(directory/'manifest.json',CORES))
    corpus = data.read(data.check(prior.CORPUS/'manifest.json',prior.CORPUS_SHA))
    datasets = []
    for i,name in enumerate(prior.DONORS):
        donor = prior.CORPUS/name
        provenance = data.read(data.check(donor/'manifest.json',corpus['source_manifests'][name]))
        with np.load(data.check(donor/'features.npz',provenance['files']['features.npz'])) as z:
            targets = z['mel'][:,SELECT].astype(float)
        with np.load(data.check(directory/(name+'.npz'),core['speakers'][name]['file_sha256'])) as z:
            arrays = {k:z[k] for k in z.files}
        for j,start in enumerate(prior.STARTS):
            x = arrays['x'][j]
            base = original.corrected(x,arrays['baseline'][j].astype(float),model['waveform'])[0]
            metric = original.Estoi(arrays['pcm'][j],prior.SEED+100*i+j)
            if not metric.usable:
                raise ValueError('unexpected unscorable donor block')
            weighted = copy(metric)
            weighted.target = metric.target.copy()
            weighted.target[:,-1,:] *= 4
            pulse = original.PulseBlock(arrays['carrier'][j],arrays['eligible'][j],0,int(start-1))
            datasets.append((x,base,targets[start:start+prior.SIZE],pulse,metric,weighted))
    return datasets


def corrected(x, base, weights):
    change = np.tanh(x @ weights)
    raw = base[:,SELECT] + .6*change
    out = base.copy()
    out[:,SELECT] = np.clip(raw,0,20)
    return out, change, (raw>0)&(raw<20)


def gradient(block, weights, gain, weighted):
    x, base, known, pulse, metric, upper = block
    bands, delta, valid = corrected(x,base,weights)
    raw,mags = pulse.forward(bands)
    level = raw*gain
    val, derivative = (upper if weighted else metric).score_gradient(np.clip(level,-32767,32767))
    grad = -pulse.backward(derivative*gain*(np.abs(level)<32767),mags)[:,SELECT]
    residual = bands[1:-1,SELECT]-known
    grad[1:-1] += .04*residual/residual.size
    return -val+.02*np.mean(residual**2), x.T @ (.6*grad*valid*(1-delta**2))


def fit():
    data.check(HERE/'protocol.md',PROTOCOL)
    model,cal = prior.frozen(0)
    training = blocks(model)
    opts = {}
    for name in ('equal','weighted'):
        opt = original.Adam()
        opt.weights = np.zeros((129,3))
        opt.first = np.zeros_like(opt.weights)
        opt.second = np.zeros_like(opt.weights)
        opts[name] = opt
    rng = np.random.default_rng(1251)
    w = rng.normal(scale=.01,size=(129,3))
    checks = []
    for i in range(4):
        d = rng.normal(size=w.shape)
        _,g = gradient(training[i],w,cal['gain'],True)
        eps = 1e-6
        hi = gradient(training[i],w+eps*d,cal['gain'],True)[0]
        lo = gradient(training[i],w-eps*d,cal['gain'],True)[0]
        analytic = float(np.sum(g*d))
        numeric = (hi-lo)/(2*eps)
        relative = abs(analytic-numeric)/max(1e-6,abs(analytic),abs(numeric))
        if relative>1e-4:
            raise ValueError(f'weighted objective gradient differs by {relative}')
        checks.append(dict(analytic=analytic,numeric=float(numeric),relative=float(relative)))
    history = []
    for epoch,lr in enumerate((.004,.002,.0007)):
        order = np.random.default_rng([20261202,1251,epoch]).permutation(len(training))
        metrics = {k:[] for k in opts}
        for batch in order.reshape(-1,6):
            for name,opt in opts.items():
                total = np.zeros_like(opt.weights)
                for i in batch:
                    loss,g = gradient(training[i],opt.weights,cal['gain'],name=='weighted')
                    total += g
                    metrics[name].append(loss)
                opt.update(total/len(batch),lr)
        history.append({k:float(np.mean(v)) for k,v in metrics.items()})
        print('epoch',epoch+1,history[-1],flush=True)
    WORK.mkdir(exist_ok=True,parents=True)
    path = WORK/'weights.npz'
    data.store(path,**{k:v.weights.astype('f4') for k,v in opts.items()})
    data.write(WORK/'fit.json',dict(protocol_sha256=PROTOCOL,donor_cores_sha256=CORES,training_donors=list(prior.DONORS),
               model_sha256=data.digest(path),base_sha256=cal['weights_sha256'],gain=cal['gain'],epochs=history,
               gradient_checks=checks,updates=opts['weighted'].step,training_blocks=len(training),fit_sha256=data.digest(Path(__file__))))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        fit()
