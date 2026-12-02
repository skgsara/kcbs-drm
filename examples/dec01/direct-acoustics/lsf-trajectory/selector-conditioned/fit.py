"""Use public selector classes to constrain donor acoustic motion on separated speakers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from model import infer,pairs
from prepare import inputs,quotient_bounds,stabilize,tables
from trace import CORPUS,WORK,sha

def digest_array(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def selector(words,mask,layout,books):
    """Only the observed regular prefix and top two LVQ rank bits are compared."""
    out=np.full(len(words),-1,int)
    for kind,book in enumerate(books):
        at=np.flatnonzero(layout==kind)
        if len(at)==0:
            continue
        # Bits 6 and 7 (GENERIC) or bit 7 (VOICED) belong to the first regular index.
        coarse=words[at,0] & (3 if kind==0 else 1)
        lo,hi=quotient_bounds(words[at],mask[at],43-book.width,book.width,1)
        lo,hi=lo>>(book.width-2),hi>>(book.width-2)
        known=(lo==hi)&mask[at,0]
        out[at[known]]=4*coarse[known].astype(int)+lo[known]
    return out

def read_inputs(folder,books,donor):
    manifests=json.loads((folder/'manifest.json').read_text())['files']
    name='features.npz' if donor else 'projected.npz'
    file=folder/name
    assert sha(file)==manifests[name]
    with np.load(file,allow_pickle=False) as archive:
        words,mask=[archive[key][:3000] for key in ('words','observed')]
    coords=np.arange(3000)
    data=inputs(words,mask,coords,books,True)
    labels=selector(words,mask,data['layout'],books)
    replaced=np.where(mask,words,255-words).astype(np.uint8)
    assert np.array_equal(selector(replaced,mask,data['layout'],books),labels)
    data['labels']=labels
    if donor:
        with np.load(WORK/(folder.name+'-truth.npz')) as truth:
            data['truth']=truth['endpoint'].astype(float)
        assert np.isfinite(data['truth'][data['layout']>=0]).all()
    return data

def transfer(x,key,library,donor_key,velocity,scale):
    delta=np.zeros((len(x),16))
    applied=np.zeros(len(x),bool)
    for value in np.unique(key):
        if value<0:
            continue
        allowed=np.flatnonzero(donor_key==value)
        if len(allowed)<12:
            continue
        at=np.flatnonzero(key==value)
        tree=cKDTree(library[allowed]/scale)
        _,nearest=tree.query(x[at]/scale,k=12)
        delta[at]=velocity[allowed[nearest]].mean(axis=1)
        applied[at]=True
    return delta,applied

def control():
    rng=np.random.default_rng(68020)
    k=np.repeat(np.arange(4),32)
    old=np.tile(np.arange(1,17)*360.,(len(k),1))
    d=rng.normal(0,5,(4,16))+np.array([-100,-40,35,90])[:,None]
    x=np.column_stack([old,old])
    delta,ok=transfer(x,k,x,k,d[k],np.ones(32))
    unrelated,_=transfer(x,np.zeros_like(k),x,np.zeros_like(k),d[k],np.ones(32))
    assert ok.all() and np.abs(delta-d[k]).max()<1.e-10
    assert np.sqrt(np.mean((unrelated-d[k])**2))>40

def join(sources):
    data={k:np.concatenate([s[k] for s in sources]) for k in sources[0] if k!='truth'}
    data['coords']=np.concatenate([np.arange(len(s['coords']))+10000*i for i,s in enumerate(sources)])
    return data

def forecast(books):
    train_names=sorted(p for p in (CORPUS/'donors').glob('s[0-9][0-9]'))
    hold_names=sorted(p for p in (CORPUS/'holdouts').glob('s[0-9][0-9]'))
    assert len(train_names)==16 and len(hold_names)==8 and not {p.name for p in train_names}&{p.name for p in hold_names}
    train=[read_inputs(p,books,True) for p in train_names]
    held=join([read_inputs(p,books,False) for p in hold_names])
    # The original method's donor fit sees no held endpoint labels.
    prior,_=infer(train+[held],len(train))
    bank,layout,key,velocity=[],[],[],[]
    for s in train:
        i=pairs(s)
        i=i[s['labels'][i]>=0]
        bank.append(np.column_stack([s['truth'][i-1],s['truth'][i]]))
        velocity.append(s['truth'][i]-s['truth'][i-1])
        layout.extend(s['layout'][i]);key.extend(s['labels'][i])
    bank=np.concatenate(bank);velocity=np.concatenate(velocity)
    layout=np.asarray(layout);key=np.asarray(key)
    scale=np.maximum(50,bank.std(axis=0))
    ordered=prior['ordered'];i=pairs(held)
    low=held['layout'][i];sel=held['labels'][i]
    x=np.column_stack([ordered[i-1],prior['independent'][i]])
    shuffle=sel.copy()
    rng=np.random.default_rng(68021)
    for name_index in range(len(hold_names)):
        for t in np.unique(low):
            spots=np.flatnonzero((i//3000==name_index)&(low==t)&(sel>=0))
            spots=rng.permutation(spots)
            shuffle[spots]=sel[np.roll(spots,1)]
    arms={'ordered':ordered};counts={}
    for name,testkeys,sourcekeys in [('selector',64*low+sel,64*layout+key),
                                     ('layout_only',low,layout),
                                     ('displaced',64*low+shuffle,64*layout+key)]:
        move,use=transfer(x,testkeys,bank,sourcekeys,velocity,scale)
        use &= sel>=0
        idx=i[use]
        values=ordered.copy()
        values[idx]=stabilize(.5*ordered[idx]+.5*(ordered[idx-1]+move[use]))
        bound=idx[held['reason'][idx]!=0]
        values[bound]=np.clip(values[bound],held['bounds'][bound,0],held['bounds'][bound,2])
        assert np.all(np.diff(values[idx],axis=1)>=70-1.e-5)
        arms[name]=values
        counts[name]=[int(((idx//3000)==n).sum()) for n in range(len(hold_names))]
    result=dict(protocol_sha256=sha(HERE/'protocol.md'),code_sha256=sha(Path(__file__)),
                trace_code_sha256=sha(HERE/'trace.py'),donors=[p.name for p in train_names],
                donors_pairs=len(bank),held=[p.name for p in hold_names],applied=counts,
                synthetic_motion_passed=True,excluded_octet_invariance=True,files={},scored={})
    eligible=held['layout']>=0
    for n,folder in enumerate(hold_names):
        sub=slice(3000*n,3000*n+3000)
        active=eligible[sub]
        pred={k:v[sub][active].astype('<f4') for k,v in arms.items()}
        result['files'][folder.name]=dict(forecast={k:digest_array(v) for k,v in pred.items()},
                                        projection_sha256=sha(folder/'projected.npz'),
                                        eligible=int(active.sum()))
    seal=WORK/'prediction-seal.json'
    seal.write_text(json.dumps(result,indent=2)+'\n')
    for n,folder in enumerate(hold_names):
        sub=slice(3000*n,3000*n+3000);active=eligible[sub]
        with np.load(WORK/(folder.name+'-truth.npz')) as truth_file:
            truth=truth_file['endpoint'][active]
        assert np.isfinite(truth).all()
        scores={}
        for k,v in arms.items():
            pred=v[sub][active].astype('<f4')
            assert digest_array(pred)==result['files'][folder.name]['forecast'][k]
            err=(pred.astype(float)-truth)**2
            scores[k]=dict(rmse_hz=float(np.sqrt(err.mean())),low8_rmse_hz=float(np.sqrt(err[:,:8].mean())))
        result['scored'][folder.name]=scores
    weights=[v['eligible'] for v in result['files'].values()]
    pool={k:float(np.sqrt(np.average([x[k]['rmse_hz']**2 for x in result['scored'].values()],weights=weights))) for k in arms}
    wins={k:sum(row['selector']['rmse_hz']<row[k]['rmse_hz'] for row in result['scored'].values()) for k in ('ordered','layout_only','displaced')}
    gain=1-pool['selector']/pool['ordered']
    result.update(prediction_seal_sha256=sha(seal),pooled_rmse_hz=pool,wins=wins,gain=gain,
                  waveform_eligible=bool(gain>=.03 and min(wins.values())>=6))
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(pool,wins,gain,flush=True)

if __name__=='__main__':
    control()
    with TemporaryDirectory() as tmp:forecast(tables(Path(tmp)))
