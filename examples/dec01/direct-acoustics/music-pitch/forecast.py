"""Fit a synthetic-only note model and seal predictions using only the visible word projection."""
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from corpus import BASE, HARMONIES, HERE, NAMES, ROOT, VISIBLE, WORK, digest, raw, write_json

sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_tcx_pitch import _lag, tcx_ltp_pitch_fields
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds

PROTOCOL='140e2aed4234d3a18f80a61f14a5a9e6219224bedf909ac1c4b918e4e23ba99d'
DONORS='0b60dc60009197e9dd9d34fda6c8e3250a5abdc310ac387b0725f3abcb4896e2'
RADIO={'3205':'14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06',
       '6140':'8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c'}


def verified(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'File differs from its registration: {path}')
    return path


def hist(lags):
    midi=69+12*np.log2((12800/np.asarray(lags))/440)
    low=np.floor(midi).astype(int)
    frac=midi-low
    return (np.bincount(low%12,1-frac,minlength=12)+np.bincount((low+1)%12,frac,minlength=12))/len(midi)


def features(w):
    if w.ndim!=2 or w.shape[1]!=33 or w.dtype!=np.uint8 or np.any(w[:,~VISIBLE]):
        raise ValueError('Predictor accepts only the 22 directly visible octets')
    mask=np.broadcast_to(VISIBLE,w.shape)
    physics=np.zeros((len(w),3,12))
    eligible=((w[:,0]&0xfc)==0xfc)&((w[:,6]&0x18)==0x18)
    for byte6 in np.unique(w[eligible,6]):
        picked=eligible&(w[:,6]==byte6)
        fields=tcx_ltp_pitch_fields(w[np.flatnonzero(picked)[0]],VISIBLE)
        for layout in ('long_index','short_index'):
            low,high=fields[layout]
            physics[picked,0]+=hist([_lag(i) for i in range(low,high+1)])/2
    pairs=generic_pitch_pairs(w,mask)
    for i in np.flatnonzero(np.isfinite(pairs).any(axis=(1,2))):
        groups=[hist(row[np.isfinite(row)]) for row in pairs[i] if np.isfinite(row).any()]
        physics[i,1]=np.mean(groups,axis=0)
    low,high,_=voiced_pitch_bounds(w,mask)
    lo,hi=low[:,0],high[:,0]
    for a,b in np.unique(np.c_[lo[np.isfinite(lo)],hi[np.isfinite(lo)]],axis=0):
        physics[(lo==a)&(hi==b),2]=hist(np.arange(a,b+.125,.25))
    observed=w[:,VISIBLE]
    features=np.column_stack([observed,np.unpackbits(observed,axis=1),physics.reshape(len(w),36)]).astype(np.float32)
    total=physics.sum(axis=1)
    norm=total.sum(axis=1,keepdims=True)
    physical=np.divide(total,norm,out=np.full(total.shape,1/12),where=norm>0)
    return features,physical,(physics.sum(axis=2)>0)


def note_targets(events):
    result=np.zeros((len(events),12))
    for i,(root,kind) in enumerate(events):
        for offset in HARMONIES[kind]:
            result[i,(int(root)+offset)%12]=1/len(HARMONIES[kind])
    return result


def run():
    verified(HERE/'protocol.md',PROTOCOL)
    folder=WORK/'corpus'
    corpus=json.loads((folder/'manifest.json').read_bytes())
    if corpus['protocol_sha256']!=PROTOCOL or corpus['implementation_sha256']!=digest(HERE/'corpus.py'):
        raise ValueError('Synthetic corpus does not match the frozen specification')
    fit_x=[];fit_y=[]
    for name in NAMES[:6]:
        r=corpus['sources'][name]
        with np.load(verified(folder/r['file'],r['sha256']),allow_pickle=False) as z:
            events=z['events']; words=z['words'].reshape(-1,30,33)[:,6:24:2].reshape(-1,33)
        fit_x.append(features(words)[0])
        fit_y.append(np.repeat(note_targets(events),9,axis=0))
    fit=ExtraTreesRegressor(n_estimators=96,max_depth=18,min_samples_leaf=4,max_features=.6,
                            random_state=20270131,n_jobs=1)
    fit.fit(np.vstack(fit_x),np.vstack(fit_y))
    out=WORK/'forecasts'
    out.mkdir(parents=True,exist_ok=True)
    sources={}
    def predict(name,words,coords,source_pin):
        x,phy,support=features(words)
        learned=fit.predict(x)
        learned=np.maximum(learned,0);learned/=learned.sum(axis=1,keepdims=True)
        if not np.isfinite(learned).all() or not np.allclose(phy.sum(axis=1),1):
            raise ValueError('Invalid class probability vector')
        path=out/(name+'.npz')
        np.savez_compressed(path,learned=learned,physical=phy,support=support,coords=coords)
        sources[name]=dict(file=path.name,sha256=digest(path),visible_words_sha256=raw(words),source_sha256=source_pin,
                           first_coordinate=int(coords[0]),frames=len(words),physical_support=support.sum(axis=0).tolist())
        return learned,phy
    for name in NAMES[6:]:
        r=corpus['sources'][name]
        with np.load(verified(folder/r['file'],r['sha256']),allow_pickle=False) as z:
            words=z['words']
        predict(name,words,np.arange(len(words)),r['sha256'])
    donor_folder=BASE/'music-donor-spectrum/donors'
    real=json.loads(verified(donor_folder/'manifest.json',DONORS).read_bytes())
    for name,r in real['sources'].items():
        with np.load(verified(donor_folder/r['file'],r['sha256']),allow_pickle=False) as z:
            words=z['words']
        if raw(words)!=r['words_sha256']:
            raise ValueError('Known-source word hash differs')
        predict(name,words,np.arange(len(words)),r['sha256'])
    past=None
    for name,pin in RADIO.items():
        path=ROOT/'work/dec01-iq/nov27-research'/('rf-'+name)/'transport/direct-slots.npz'
        with np.load(verified(path,pin),allow_pickle=False) as z:
            grid=(20*z['ticks'][:,None]+np.arange(20)).ravel()
            eligible=(grid>=2631293400)&(grid<2631294000)
            words=z['direct_octets'].reshape(-1,33)[eligible]
            mask=z['direct_octet_mask'].reshape(-1,33)[eligible]
        coords=grid[eligible]
        np.testing.assert_array_equal(coords,np.arange(2631293400,2631294000))
        np.testing.assert_array_equal(mask,np.broadcast_to(VISIBLE,words.shape))
        arms=predict(name,words,coords,pin)
        if past is not None:
            if raw(words)!=past[0] or any(not np.array_equal(s,t) for s,t in zip(arms,past[1],strict=True)):
                raise ValueError('Independent RF pitch forecasts disagree')
        past=raw(words),arms
    write_json(out/'seal.json',dict(protocol_sha256=PROTOCOL,forecast_code_sha256=digest(Path(__file__)),
               corpus_sha256=digest(folder/'manifest.json'),train_timbres=list(NAMES[:6]),train_rows=sum(map(len,fit_y)),
               training_target_sha256=raw(np.vstack(fit_y)),public_source_manifest_sha256=DONORS,independent_rf_equal=True,sources=sources))


if __name__=='__main__':
    run()
