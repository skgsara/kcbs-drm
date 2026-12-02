"""Train a rotation-equivariant natural chroma model and render six label-blind projections."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d
from sklearn.ensemble import ExtraTreesRegressor

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import forecast as prior
from corpus import BASE, ROOT, NAMES, VISIBLE, digest, raw, write_json
from score import CHROMA, chroma

PROTOCOL='9c4ccf17e55ddb89ffa6c59ecb320e70e494132db681c467beeff054c73ea093'
WORK=BASE/'music-pitch/natural'
MONTAGE=BASE/'programme-selection/source-trained/controls'
FRESH=BASE/'music-donor-spectrum/calibration/controls'
MONTAGE_PIN='d3a38bb2619c470e7f717e27347cdaf0c16e3539d470299748356969306f8ac7'
FRESH_PIN='6bd77be79f0384ddbac3a639bdab0bba8791bfab8cdc7398d1dd6ac6fe866e32'
OLD_SEAL='7eedb872754ed467cc6ad708f89c09e6ddc6ac2521ef753107dd055f1cf7ce5f'


def load(path,pin):
    return json.loads(prior.verified(path,pin).read_bytes())


def synthetic_model():
    manifest=load(BASE/'music-pitch/corpus/manifest.json','6fe63934a24f2f3c221503614d3ff8fc53f8358d4b3d2b064d61453ac1f555b3')
    xs=[]; ys=[]
    for name in NAMES[:6]:
        r=manifest['sources'][name]
        with np.load(prior.verified(BASE/'music-pitch/corpus'/r['file'],r['sha256'])) as z:
            xs.append(prior.features(z['words'].reshape(-1,30,33)[:,6:24:2].reshape(-1,33))[0])
            ys.append(np.repeat(prior.note_targets(z['events']),9,axis=0))
    model=ExtraTreesRegressor(n_estimators=96,max_depth=18,min_samples_leaf=4,max_features=.6,random_state=20270131,n_jobs=1)
    return model.fit(np.concatenate(xs),np.concatenate(ys))


def evidence(words,synthetic,indices=None):
    x,_,support=prior.features(words)
    old=synthetic.predict(x)
    old=np.maximum(old,0);old/=old.sum(axis=1,keepdims=True)
    distributions=np.concatenate((old[:,None,:],x[:,-36:].reshape(-1,3,12)),axis=1)
    smooth=np.concatenate([distributions,uniform_filter1d(distributions,5,axis=0,mode='nearest'),
                          uniform_filter1d(distributions,11,axis=0,mode='nearest')],axis=1)
    bytes_=np.ascontiguousarray(words[:,[0,6]])
    context=np.c_[bytes_,np.unpackbits(bytes_,axis=1),support]
    if indices is not None:
        smooth=smooth[indices];context=context[indices]
    rows=len(smooth)
    design=np.empty((rows,12,144+context.shape[1]),np.float32)
    for pc in range(12):
        design[:,pc,:144]=np.roll(smooth,-pc,axis=2).reshape(rows,144)
    design[:,:,144:]=context[:,None,:]
    return design.reshape(rows*12,-1),old


def train(synthetic):
    donor_dir=BASE/'music-donor-spectrum/donors'
    donors=load(donor_dir/'manifest.json',prior.DONORS)
    previous=load(BASE/'music-pitch/forecasts/seal.json',OLD_SEAL)['sources']
    designs=[];targets=[];weights=[];record={}
    for name,row in donors['sources'].items():
        with np.load(prior.verified(donor_dir/row['file'],row['sha256'])) as z:
            words=z['words'];pcm=z['stock']
        if raw(pcm)!=row['stock_pcm_sha256'] or raw(words)!=row['words_sha256']:
            raise ValueError('Unexpected donor data')
        label=chroma.chroma(pcm.ravel())
        a=label['present']&(label['rms']>=label['rms'].max()*10**(-50/20))
        centers=2048+800*np.arange(len(a))
        word_centers=320+640*np.arange(len(words))
        high=np.clip(np.searchsorted(centers,word_centers,side='right'),1,len(a)-1)
        low=high-1
        eligible=(word_centers>=centers[0])&(word_centers<=centers[-1])&a[low]&a[high]
        ix=np.flatnonzero(eligible)[::2]
        fraction=((word_centers-centers[low])/800)[:,None]
        y=label['pitch'][low]*(1-fraction)+label['pitch'][high]*fraction
        centered=y[ix]-y[eligible].mean(axis=0)
        x,old=evidence(words,synthetic,ix)
        last=previous[name]
        with np.load(prior.verified(BASE/'music-pitch/forecasts'/last['file'],last['sha256'])) as z:
            np.testing.assert_array_equal(old,z['learned'])
        designs.append(x);targets.append(centered.ravel())
        weights.append(np.full(len(centered)*12,10000/(12*len(centered))))
        record[name]=dict(words_sha256=raw(words),stock_sha256=raw(pcm),active_words=int(eligible.sum()),fit_words=len(ix),
                          centered_target_sha256=raw(centered))
    x=np.concatenate(designs);y=np.concatenate(targets);w=np.concatenate(weights)
    model=ExtraTreesRegressor(n_estimators=64,max_depth=15,min_samples_leaf=30,max_features=.6,random_state=20270201,n_jobs=1)
    return model.fit(x,y,sample_weight=w),record


def sonify(coords,prob):
    centers=320+640*np.arange(len(prob))
    f=440*2**((np.arange(60,72)-69)/12)
    phase0=np.remainder(int(coords[0])*.02*f,1.)
    result=np.empty(640*len(prob),'<i2')
    for start in range(0,len(result),8192):
        t=np.arange(start,min(start+8192,len(result)))
        per_sample=np.column_stack([np.interp(t,centers,p) for p in prob.T])
        pos=np.maximum(per_sample-1/12,0)
        conf=np.minimum(1,12*pos.max(axis=1))
        weights=pos**2
        norm=weights.sum(axis=1,keepdims=True)
        weights=np.divide(weights,norm,where=norm>0,out=np.zeros_like(weights))
        phase=2*np.pi*(t[:,None]/32000*f+phase0)
        osc=(np.sin(phase)+.2*np.sin(2*phase))/1.2
        result[t]=np.rint(7000*conf*(weights*osc).sum(axis=1)).astype('<i2')
    return result.reshape(-1,640)


def infer(words,coords,models):
    # Caller supplies only native coordinates and their visible words.
    synthetic,natural=models
    x,old=evidence(words,synthetic)
    out=natural.predict(x).reshape(-1,12)+1/12
    out=np.maximum(out,.001);out/=out.sum(axis=1,keepdims=True)
    return dict(coords=coords,synthetic=old,natural=out,synthetic_pcm=sonify(coords,old),natural_pcm=sonify(coords,out))


def inputs():
    mixed=load(MONTAGE/'seal.json',MONTAGE_PIN)
    fresh=load(FRESH/'transmitter.json',FRESH_PIN)
    for v in ('a','b'):
        r=mixed['variants'][v]
        prior.verified(MONTAGE/v/'challenge.wav',r['iq_sha256'])
        yield ('mixed-'+v,MONTAGE/v/'rx/direct-slots.npz',r['native_direct_sha256'],90000000,4680,r['arrays_sha256']['words'])
    for v in ('fresh-a','fresh-b'):
        r=fresh['variants'][v]
        prior.verified(FRESH/v/'challenge.wav',r['iq_sha256'])
        yield (v,FRESH/v/'native/direct-slots.npz',r['native_sha256'],90000000,4000,r['words_sha256'])
    for v,pin in prior.RADIO.items():
        yield (v,ROOT/'work/dec01-iq/nov27-research'/('rf-'+v)/'transport/direct-slots.npz',pin,
               2631293400,600,None)


def run(out):
    prior.verified(HERE/'protocol.md',PROTOCOL);prior.verified(Path(chroma.__file__),CHROMA)
    synthetic=synthetic_model()
    natural,training=train(synthetic)
    out.mkdir(parents=True,exist_ok=True)
    sources={}
    for name,path,pin,start,length,words_pin in inputs():
        with np.load(prior.verified(path,pin)) as z:
            grid=(z['ticks'][:,None]*20+np.arange(20)).ravel()
            pick=(grid>=start)&(grid<start+length)
            words=z['direct_octets'].reshape(-1,33)[pick]
            mask=z['direct_octet_mask'].reshape(-1,33)[pick]
        coords=grid[pick]
        np.testing.assert_array_equal(coords,np.arange(start,start+length))
        np.testing.assert_array_equal(mask,np.broadcast_to(VISIBLE,words.shape))
        if words_pin is not None and raw(words)!=words_pin:
            raise ValueError('Native received words disagree with the transmitter receipt')
        values=infer(words,coords,(synthetic,natural))
        dest=out/(name+'.npz');np.savez_compressed(dest,**values)
        sources[name]=dict(file=dest.name,sha256=digest(dest),arrays={k:raw(v) for k,v in values.items()},frames=len(coords),
                           native_projection_sha256=pin,words_sha256=raw(words))
    for a,b in (('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')):
        for k in ('sha256','arrays','words_sha256'):
            if sources[a][k]!=sources[b][k]:raise ValueError('Independent receiver forecasts differ')
    write_json(out/'seal.json',dict(protocol_sha256=PROTOCOL,model_code_sha256=digest(Path(__file__)),synthetic_seal_sha256=OLD_SEAL,
                                    donor_registry_sha256=prior.DONORS,training=training,sources=sources))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=WORK/'forecasts')
    run(parser.parse_args().out)
