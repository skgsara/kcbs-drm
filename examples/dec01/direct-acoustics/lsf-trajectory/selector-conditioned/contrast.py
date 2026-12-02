"""Test the selector-specific part of donor motion on four further held speakers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import numpy as np

from fit import (CORPUS,HERE,WORK,control,digest_array,infer,inputs,join,pairs,
                 read_inputs,selector,sha,stabilize,tables,transfer)
from trace import ROOT,SECOND

CAL={'s08','s18','s28','s38'}
RF=ROOT/'work/dec02-spectrum/strong-words'

def held_source(name,books):
    root=RF/name
    receipt=json.loads((root/'report.json').read_text())
    path=root/'native/direct-slots.npz'
    assert sha(path)==receipt['projection_sha256']
    first=receipt['first_tick']
    with np.load(path) as z:
        pick=(z['ticks']>=first)&(z['ticks']<first+150)
        np.testing.assert_equal(z['ticks'][pick],np.arange(first,first+150))
        x,m=(z[k][pick].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
    assert len(x)==3000
    out=inputs(x,m,np.arange(len(x)),books,True)
    out['labels']=selector(x,m,out['layout'],books)
    return out

def motion(train,held):
    target=join(held)
    base,_=infer(train+[target],len(train))
    ordered=base['ordered']
    pool=[];shifts=[];categories=[];layouts=[]
    for s in train:
        i=pairs(s)
        i=i[s['labels'][i]>=0]
        pool.append(np.column_stack([s['truth'][i-1],s['truth'][i]]))
        shifts.append(s['truth'][i]-s['truth'][i-1])
        categories.append(s['labels'][i]);layouts.append(s['layout'][i])
    obs=np.concatenate(pool);delta=np.concatenate(shifts)
    key=np.concatenate(categories);lay=np.concatenate(layouts)
    scale=np.maximum(50,obs.std(axis=0))
    i=pairs(target)
    x=np.column_stack([ordered[i-1],base['independent'][i]])
    y=target['layout'][i];z=target['labels'][i]
    moved=z.copy()
    rng=np.random.default_rng(68022)
    for n in range(len(held)):
        for t in np.unique(y):
            at=np.flatnonzero((i//3000==n)&(y==t)&(z>=0))
            perm=rng.permutation(at)
            moved[perm]=z[np.roll(perm,1)]
    common,ag=transfer(x,y,obs,lay,delta,scale)
    model={}
    for name,k in [('matched',z),('displaced',moved)]:
        m,ok=transfer(x,64*y+k,obs,64*lay+key,delta,scale)
        use=ag&ok&(z>=0)
        correction=np.zeros_like(ordered)
        correction[i[use]]=m[use]-common[use]
        model[name]=correction
    return target,ordered,model

def bounded(baseline,correction,gain,target):
    valid=target['layout']>=0
    out=baseline.copy()
    out[valid]=stabilize(baseline[valid]+gain*correction[valid])
    known=target['reason']!=0
    out[known]=np.clip(out[known],target['bounds'][known,0],target['bounds'][known,2])
    assert np.all(np.diff(out[valid],axis=1)>=70-1.e-5)
    return out

def main(books):
    names=sorted(p for p in (CORPUS/'donors').glob('s[0-9][0-9]'))
    assert not (set(SECOND) & {p.name for p in names})
    train={p.name:read_inputs(p,books,True) for p in names}
    chosen=[train[n] for n in sorted(CAL)]
    calibration,ordered,contrast=motion([v for n,v in train.items() if n not in CAL],chosen)
    truth=np.concatenate([s['truth'] for s in chosen])
    valid=calibration['layout']>=0
    residual=(truth-ordered)[valid]
    step=contrast['matched'][valid]
    beta=float(np.clip(np.sum(step*residual)/max(np.sum(step**2),1e-12),0,1.5))
    held=[held_source(n,books) for n in SECOND]
    target,ordered,c=motion(list(train.values()),held)
    estimates={k:bounded(ordered,v,beta,target) for k,v in c.items()}
    estimates['ordered']=ordered
    result=dict(protocol_sha256=sha(HERE/'contrast-protocol.md'),code_sha256=sha(Path(__file__)),
                base_code_sha256=sha(HERE/'fit.py'),trace_code_sha256=sha(HERE/'trace.py'),
                calibration=sorted(CAL),direct_gain=beta,training=sorted(train),held=list(SECOND),
                calibration_words=int(valid.sum()),files={},scored={})
    for n,name in enumerate(SECOND):
        sl=slice(3000*n,3000*n+3000)
        yes=target['layout'][sl]>=0
        f=RF/name/'native/direct-slots.npz'
        result['files'][name]=dict(projection_sha256=sha(f),eligible=int(yes.sum()),
            forecast={k:digest_array(v[sl][yes].astype('<f4')) for k,v in estimates.items()})
    seal=WORK/'contrast-seal.json'
    seal.write_text(json.dumps(result,indent=2)+'\n')
    for n,name in enumerate(SECOND):
        sl=slice(3000*n,3000*n+3000);yes=target['layout'][sl]>=0
        with np.load(WORK/(name+'-truth.npz')) as tr:
            truth=tr['endpoint'][yes]
        assert np.isfinite(truth).all()
        row={}
        for k,v in estimates.items():
            pred=v[sl][yes].astype('<f4')
            assert digest_array(pred)==result['files'][name]['forecast'][k]
            err=(pred.astype(float)-truth)**2
            row[k]=dict(rmse_hz=float(np.sqrt(err.mean())),low8_rmse_hz=float(np.sqrt(err[:,:8].mean())))
        result['scored'][name]=row
    w=[row['eligible'] for row in result['files'].values()]
    pool={k:float(np.sqrt(np.average([v[k]['rmse_hz']**2 for v in result['scored'].values()],weights=w))) for k in estimates}
    wins={k:sum(v['matched']['rmse_hz']<v[k]['rmse_hz'] for v in result['scored'].values()) for k in ('ordered','displaced')}
    gain=1-pool['matched']/pool['ordered']
    result.update(prediction_seal_sha256=sha(seal),pooled_rmse_hz=pool,wins=wins,gain=gain,
                  waveform_eligible=bool(gain>=.03 and min(wins.values())>=3))
    (HERE/'contrast-results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(beta,pool,wins,gain,flush=True)

if __name__=='__main__':
    control()
    with TemporaryDirectory() as tmp:main(tables(Path(tmp)))
