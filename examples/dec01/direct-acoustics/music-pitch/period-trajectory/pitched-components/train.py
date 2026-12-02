"""Fit the upper-partial predictor and its disjoint within-training probability calibration."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest,sha256
import json
from pathlib import Path

import numpy as np
from scipy.special import expit
from sklearn.isotonic import IsotonicRegression

import partials as p

SOURCE=p.ROOT/'work/dec02-spectrum/music-artist-diversity'
REG='e1610e77870947d1186747adceefcb707212569d96c7d2006ce68cf95e2a1ce4'
STOCK='ff63c838bfc2940f324f1173d30d18ff3d6a94ae422fa49d2d370925dcbbe9c8'
PIN='eb9c314788b6447d30d71c2fa8b0f4aa19dee2fc09477d8656f2b3e7521e2311'
WORK=p.ROOT/'work/dec02-spectrum/music-period-trajectory/pitched-components'
PERIOD_FILE=p.ROOT/'models/kcbs-music-repeat-rate-v1.npz'
SEED=2026120421


def digest(file):
    with file.open('rb') as f: return file_digest(f,'sha256').hexdigest()


def check(file,pin):
    if digest(file)!=pin:raise ValueError(f'Pin mismatch at {file}')
    return file


def save(file,obj):
    with file.open('x') as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write('\n')


def records():
    check(p.HERE/'protocol.md',PIN)
    roster=json.loads(check(SOURCE/'registry.json',REG).read_bytes())['registry']
    stock=json.loads(check(SOURCE/'stock/stock.json',STOCK).read_bytes())['sources']
    if {r['track_id']:r['artist_id'] for r in roster}!={r['track_id']:r['artist_id'] for r in stock}:
        raise ValueError('Stock and licensed manifests disagree')
    if len({r['artist_id'] for r in stock})!=128 or sum(r['role']=='training' for r in stock)!=112:
        raise ValueError('Artist or split leakage')
    return stock


def prepare_one(job):
    row,out=job
    if row['role']!='training':
        raise ValueError('Fit artists only')
    key=f"{row['track_id']:06d}"
    path=SOURCE/'stock'/(key+'.npz')
    with np.load(check(path,row['track_sha256']),allow_pickle=False) as z:
        words,pcm=z['words'],z['stock']
    if sha256(pcm.tobytes()).hexdigest()!=row['stock_sha256']:
        raise ValueError('Stock hash changed')
    hz=p.period.HZ[p.period.infer(words,PERIOD_MODEL)[0]]
    x=p.features(words,hz)
    y=p.labels(pcm)
    with (out/(key+'.npz')).open('xb') as f:
        np.savez_compressed(f,x=x,y=y)
    return key


def init():
    global PERIOD_MODEL
    check(PERIOD_FILE,'92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053')
    PERIOD_MODEL=p.period.load_model(PERIOD_FILE)


def prepare(out,workers):
    out.mkdir(parents=True,exist_ok=False)
    rows=records()
    with ProcessPoolExecutor(max_workers=workers,initializer=init) as pool:
        for key in pool.map(prepare_one,[(r,out) for r in rows if r['role']=='training']):
            print(key,flush=True)


def forward(x,m):
    h=np.maximum(0,x@m['w1']+m['b1'])
    u=np.maximum(0,h@m['w2']+m['b2'])
    prediction=expit(u@m['w3']+m['b3'])
    return h,u,prediction


def infer(x,m):
    return forward(np.clip((x-m['mean'])/m['scale'],-6,6),m)[2]


def fit(cache,out):
    rows=[r for r in records() if r['role']=='training']
    calibrate={max(r['track_id'] for r in rows if r['genre']==g) for g in {r['genre'] for r in rows}}
    rng=np.random.default_rng(SEED)
    xs=[];ys=[];slices=[];ids=[];valid=[]
    for r in sorted(rows,key=lambda z:z['track_id']):
        key=r['track_id']
        path=cache/f'{key:06d}.npz'
        with np.load(path,allow_pickle=False) as z:a,b=z['x'],z['y']
        if key in calibrate:
            valid.append((a,b));continue
        xs.append(a);ys.append(b);ids.append(key)
        start=0 if not slices else slices[-1][1]
        slices.append((start,start+len(a)))
    x=np.concatenate(xs);y=np.concatenate(ys);del xs,ys
    mean=np.mean(x,axis=0,dtype='f8').astype('f4')
    scale=np.maximum(np.std(x,axis=0,dtype='f8'),1.e-5).astype('f4')
    x-=mean;x/=scale;np.clip(x,-6,6,out=x)
    m={}
    for i,(a,b) in enumerate([(x.shape[1],128),(128,64),(64,2*p.NB)],1):
        m['w'+str(i)]=(rng.standard_normal((a,b))*np.sqrt(2/a)).astype('f4')
        m['b'+str(i)]=np.zeros(b,'f4')
    prior=y[:,:p.NB].mean(axis=0)
    m['b3'][:p.NB]=np.log(4*np.maximum(prior,1e-6)/np.maximum(1-prior,1e-6))
    mom={k:np.zeros_like(v) for k,v in m.items()};var={k:np.zeros_like(v) for k,v in m.items()}
    step=0
    for epoch in range(16):
        picked=np.concatenate([a+rng.choice(b-a,384,replace=False) for a,b in slices])
        rng.shuffle(picked)
        for batch in np.array_split(picked,np.arange(256,len(picked),256)):
            step+=1
            xx,yy=x[batch],y[batch]
            h,u,prob=forward(xx,m)
            oc=yy[:,:p.NB]
            a,b=np.split(prob,2,axis=1)
            deriv=np.column_stack([(a-oc)*(1+3*oc)/oc.size,2*(b-yy[:,p.NB:])*b*(1-b)*oc/max(1.,oc.sum())])
            grad={'w3':u.T@deriv,'b3':deriv.sum(axis=0)}
            d=deriv@m['w3'].T*(u>0)
            grad.update(w2=h.T@d,b2=d.sum(axis=0))
            d=d@m['w2'].T*(h>0)
            grad.update(w1=xx.T@d,b1=d.sum(axis=0))
            for k,g in grad.items():
                mom[k]=.9*mom[k]+.1*g
                var[k]=.999*var[k]+.001*g*g
                m[k]-=.001*(mom[k]/(1-.9**step))/(np.sqrt(var[k]/(1-.999**step))+1e-8)
    m.update(mean=mean,scale=scale,prior=prior)
    predicted=np.concatenate([infer(a,m)[:,:p.NB].ravel() for a,b in valid])
    actual=np.concatenate([b[:,:p.NB].ravel() for a,b in valid])
    calibration=IsotonicRegression(out_of_bounds='clip').fit(predicted,actual)
    m.update(cal_x=calibration.X_thresholds_,cal_y=calibration.y_thresholds_)
    out.mkdir(parents=True,exist_ok=False)
    with (out/'model.npz').open('xb') as f:np.savez_compressed(f,**m)
    save(out/'fit.json',dict(protocol_sha256=PIN,registry_sha256=REG,stock_manifest_sha256=STOCK,
         preparation_and_training_code_sha256=digest(Path(__file__)),target_code_sha256=digest(p.HERE/'partials.py'),
         training_track_ids=ids,calibration_track_ids=sorted(calibrate),fitting_words=len(x),
         calibration_words=len(actual)//p.NB,model_sha256=digest(out/'model.npz')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('prepare','fit'))
    parser.add_argument('cache',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--workers',type=int,choices=(1,2),default=1)
    args=parser.parse_args()
    if args.stage=='prepare':prepare(args.cache,args.workers)
    else:fit(args.cache,args.out)
