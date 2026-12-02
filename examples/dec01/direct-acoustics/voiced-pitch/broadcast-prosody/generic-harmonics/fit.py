"""Calibrate the acoustic reliability of an added GENERIC branch using Seoul donors only."""
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forecast import AC, FIELD, ROOT, WORK, checked, read, save, sha
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(AC/'generic-pitch/estimate'))
from select_branch import estimate
from evs_direct_gain_bounds import joint_gain_bounds
from voiced_score import word_pitch

PIN='195c95eaf5f390ae0d074751417c2959c9ef1ec1ba7838e50fdaf8fcd1f1c9e7'
OUT=WORK/'generic-harmonics'
OUT.mkdir(exist_ok=True)
N=3000


def candidates(words,mask,coords):
    pairs,choice,_=estimate(words,mask,coords)
    final=pairs[:,:,1]
    valid=np.isfinite(final)
    single=valid.sum(axis=1)==1
    ambiguous=valid.all(axis=1) & (final[:,0]!=final[:,1])
    pitch=np.full(len(words),np.nan)
    eligible=(choice>=0)&(single|ambiguous)
    rows=np.flatnonzero(eligible)
    pitch[rows]=12800/final[rows,choice[rows]]
    rows=np.flatnonzero(eligible & (pitch>=65) & (pitch<=400))
    gains=joint_gain_bounds(words[rows],mask[rows])
    separation=np.zeros(len(rows))
    double=ambiguous[rows]
    separation[double]=np.abs(12*np.log2(final[rows[double],0]/final[rows[double],1]))
    x=np.nan_to_num(np.column_stack((gains.visible_bits,gains.pitch_min,gains.pitch_mean,gains.pitch_max,
                                     double,separation)),nan=0)
    return rows,pitch[rows],np.where(single[rows],1,2).astype(np.uint8),x


def fit(x,y):
    scale=StandardScaler().fit(x)
    model=LogisticRegression(C=1.,max_iter=500,solver='lbfgs').fit(scale.transform(x),y)
    return dict(mean=scale.mean_,scale=scale.scale_,weights=model.coef_[0],bias=model.intercept_[0])


def predict(x,parameters):
    return expit((x-parameters['mean'])/parameters['scale'] @ parameters['weights'] + parameters['bias'])


def by_class(kind, labels, measured, take):
    output={}
    for j,name in ((1,'one_branch'),(2,'estimated_branch'),(0,'all')):
        keep=take & ((kind==j) if j else True)
        output[name]=dict(words=int(keep.sum()),measurable=int((keep&measured).sum()),hits=int((keep&labels).sum()))
    return output


def main():
    checked(HERE/'protocol.md',PIN)
    data=[]
    manifest={}
    for i,path in enumerate(sorted((FIELD/'speaker-diversity/donors').glob('s*'))):
        with np.load(path/'features.npz') as z:
            words,mask,coords=z['words'][:N],z['observed'][:N],z['coords'][:N]
        pcm=np.fromfile(path/'stock.pcm','<i2',count=N*640)
        rows,hz,kind,x=candidates(words,mask,coords)
        ref=word_pitch(pcm,rows)
        correct=np.abs(1200*np.log2(hz/ref))<=100
        data.append((x,correct,np.isfinite(ref),kind,np.full(len(x),i)))
        manifest[path.name]=dict(features=sha(path/'features.npz'),stock=sha(path/'stock.pcm'))
        print(path.name,len(rows),flush=True)
    x,y,periodic,kind,speaker=map(np.concatenate,zip(*data))
    probs=np.full(len(y),np.nan)
    for fold in range(4):
        held=speaker%4==fold
        probs[held]=predict(x[held],fit(x[~held],y[~held]))
    grid=[]
    for cutoff in np.arange(25,86,5)/100:
        take=probs>=cutoff
        hit=int(np.sum(y&take))
        n=int(take.sum())
        grid.append(dict(cutoff=float(cutoff),retained=n,hits=hit,utility=hit-.75*(n-hit)))
    choice=max((r for r in grid if r['retained']>=200),key=lambda r:(r['utility'],r['cutoff']))['cutoff']
    params=fit(x,y)
    np.savez_compressed(OUT/'model.npz',cutoff=choice,**params)
    save(HERE/'training.json',dict(protocol=PIN,calibration=sha(Path(__file__)),selector=sha(AC/'generic-pitch/estimate/select_branch.py'),
           public_gain=sha(ROOT/'scripts/evs_direct_gain_bounds.py'),model=sha(OUT/'model.npz'),cutoff=choice,
           donors=manifest,candidate=by_class(kind,y,periodic,np.ones(len(y),bool)),
           retained=by_class(kind,y,periodic,probs>=choice),grid=grid))
    print(choice,grid,flush=True)


if __name__=='__main__':
    main()
