"""Train out-of-speaker direct-feature predictors of aligned donor phone classes."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
from scipy.linalg import solve
from scipy.special import softmax
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ACOUSTICS=HERE.parent
sys.path.append(str(ACOUSTICS/'low-band-categorical'))
import donors as prior

WORK=prior.SPECTRUM/'phonetic-envelope'
DONORS=prior.DONORS
CORPUS=prior.ROOT/'work/dec01-iq/seoul-speech'
LABEL='63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'
PINS='8c6520c9d8c0cf8a42bf009dcf8485f2ed82c973b1344854d1666c9c70860368'
CLASSES={'aa':('aa',),'vv':('vv',),'ee':('ee',),'ii':('ii',),'xx':('xx',),'oo':('oo',),'uu':('uu',),
         'other_vowel':('ya','yv','ye','yo','yu','wa','wv','we','wi','xi'), 'nasal':('nn','mm','ng'),
         'lateral':('ll',),'stop':('k0','kk','kh','p0','pp','ph','t0','tt','th'),
         'affricate':('c0','cc','ch'),'fricative':('s0','ss','hh'),'silence':('<SIL>',)}
LOOKUP={label:i for i,values in enumerate(CLASSES.values()) for label in values}
CLOCK=np.arange(3000,11000)
ARMS=('aligned','shuffled')


def write_json(path,row):
    prior.save(path,lambda f:f.write((json.dumps(row,indent=2,allow_nan=False)+'\n').encode()))


def phone_indices(text):
    tiers=[t for t in re.split(r'item \[\d+\]:',text) if 'name = "phoneme"' in t]
    if len(tiers)!=1:
        raise ValueError('unexpected phoneme tiers')
    rows=re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"',tiers[0])
    expected=int(re.search(r'intervals: size = (\d+)',tiers[0])[1])
    if len(rows)!=expected or not rows:
        raise ValueError('incomplete phoneme intervals')
    # Half-open labeled intervals, evaluated at every exact receiver frame center.
    times=(CLOCK+.5)/50
    first=np.array([float(r[0]) for r in rows]); last=np.array([float(r[1]) for r in rows]); labels=[r[2] for r in rows]
    idx=np.searchsorted(first,times,side='right')-1
    if np.any(idx<0) or np.any(times>=last[idx]) or not np.all(first[1:]==last[:-1]):
        raise ValueError('nonunique or uncovered frame centers')
    decoded=[]
    for i in idx:
        label=labels[i]
        if label not in LOOKUP and not (label.startswith('<') and label.endswith('>')):
            raise ValueError(f'unknown ordinary phone {label}')
        decoded.append(LOOKUP.get(label,-1))
    return np.array(decoded,dtype=np.int16)


def donor_labels():
    archive=prior.check(CORPUS/'label.tgz',LABEL)
    phones,pins={},{}
    with tarfile.open(archive) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as safe:
        for name in DONORS:
            pin=prior.load_json(CORPUS/'prepared'/name/'manifest.json')
            member=pin['recording']+'.TextGrid'; blob=safe.read(member)
            if sha256(blob).hexdigest()!=pin['label_sha256']:
                raise ValueError(f'{name}: TextGrid digest differs')
            y=phone_indices(blob.decode('utf-16'))
            phones[name]=y; pins[name]=dict(member=member,sha256=pin['label_sha256'],classes_sha256=prior.raw_hash(y),
                                           valid=int((y>=0).sum()),ignored=int((y<0).sum()))
    return phones,pins


def direct_design(physical, positions):
    i=np.clip(positions[:,None]+np.arange(-2,3),0,len(physical)-1)
    return np.column_stack((physical[positions],physical[i].mean(axis=1,dtype=np.float64))).astype(np.float32)


def moments(x,y,ordinal):
    ok=y>=0; a=x[ok].astype(float); v=y[ok]; total=len(v)
    shuffled=np.random.default_rng([20270117,ordinal]).permutation(v)
    cross={arm:np.array([a[classes==i].sum(axis=0) for i in range(14)]).T
           for arm,classes in zip(ARMS,(v,shuffled),strict=True)}
    return dict(n=total,gram=a.T@a,sum=a.sum(axis=0),counts=np.bincount(v,minlength=14),cross=cross)


def fit(train):
    n=sum(r['n'] for r in train)
    mean=sum(r['sum'] for r in train)/n
    prob=sum(r['counts'] for r in train)/n
    cov=sum(r['gram'] for r in train)/n-np.outer(mean,mean)
    scale=np.maximum(np.sqrt(np.maximum(0,np.diag(cov))),.1)
    gram=cov/np.outer(scale,scale)
    gram.flat[::len(gram)+1]+=.02
    beta={}
    for arm in ARMS:
        xy=sum(r['cross'][arm] for r in train)/n
        beta[arm]=solve(gram,(xy-np.outer(mean,prob))/scale[:,None],assume_a='pos')
    return dict(mean=mean,scale=scale,intercept=prob,**beta)


def posterior(x,weights):
    z=(x.astype(float)-weights['mean'])/weights['scale']
    return {arm:softmax(4*(z@weights[arm]+weights['intercept']),axis=1).astype(np.float32) for arm in ARMS}


def run(work):
    prior.check(HERE/'protocol.md',PINS)
    path=work/'phones'; path.mkdir(parents=True,exist_ok=True)
    y,pins=donor_labels(); registry=prior.load_json(prior.check(ACOUSTICS/'seoul-temporal/receipt.json',prior.MEL_PINS))
    rows={r['speaker']:r for r in registry['training_sources'] if r['speaker'] in DONORS}
    scores,stats,data={},[],{}
    for s,name in enumerate(DONORS):
        source=prior.check(prior.FEATURES/(name+'.npz'),rows[name]['sha256'])
        with np.load(source,allow_pickle=False) as a:
            physical=a['continuous']
        design=direct_design(physical,np.arange(2998,11002))
        data[name]=design; stats.append(moments(design[2:-2],y[name],s))
    for fold in range(3):
        ids=[i for i in range(12) if i%3!=fold]
        weights=fit([stats[i] for i in ids]); file=path/f'fold-{fold}.npz'
        prior.save(file,lambda f:np.savez_compressed(f,**weights))
        for i,name in enumerate(DONORS):
            if i in ids: continue
            prediction=posterior(data.pop(name),weights); file=path/(name+'.npz')
            prior.save(file,lambda f:np.savez_compressed(f,**prediction))
            target=y[name]; keep=target>=0; target=target[keep]
            scores[name]={}
            for arm,prob in prediction.items():
                inferred=np.argmax(prob[2:-2][keep],axis=1)
                acc=[np.mean(inferred[target==v]==v) for v in np.unique(target)]
                scores[name][arm]=dict(accuracy=float(np.mean(target==inferred)),macro_recall=float(np.mean(acc)),valid=len(target))
            pins[name].update(weights_fold=fold,posteriors_sha256=prior.digest(file))
    draws=np.random.default_rng(20270117).integers(0,12,(10000,12)); summary={}
    for key in ('accuracy','macro_recall'):
        a,b=(np.array([scores[n][arm][key] for n in DONORS]) for arm in ARMS)
        diff=a-b
        summary[key]=dict(aligned_mean=float(a.mean()),shuffled_mean=float(b.mean()),paired_difference=float(diff.mean()),
                          speaker_bootstrap_95=np.quantile(diff[draws].mean(axis=1),[.025,.975]).tolist())
    record=dict(protocol_sha256=PINS,script_sha256=prior.digest(Path(__file__)),label_archive_sha256=LABEL,
                mapping=CLASSES,donors=pins,total_frames=96000,valid_centers=sum(p['valid'] for p in pins.values()),
                weight_sha256=[prior.digest(path/f'fold-{f}.npz') for f in range(3)],scores=scores,summary=summary)
    write_json(path/'manifest.json',record)
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',type=Path,default=WORK)
    with threadpool_limits(limits=1): run(p.parse_args().work.resolve())
