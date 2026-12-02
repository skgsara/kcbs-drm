"""Freeze speaker-trained magnitude-only forecasts from direct IQ fields and contextual PCM."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
from scipy.spatial.distance import cdist

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from fields import Reader
from stock import OUT, ROOT, digest
sys.path.insert(0,str(HERE.parent.parent/'speech-overlay'))
import inactive as h
from project_evs_group import DIRECT_COLUMNS
from estimate_kcbs_speech import observed

WORK = OUT/'neighbors'
PROTOCOL = '8f55213c7ad9737d4d9434f6de7b3505a10da262d42846e6a88e5ea728007f3e'
ARMS = ('matched','rotated','context')


def words_from_projection(path):
    with np.load(path,allow_pickle=False) as z:
        if 'words' in z:
            assert np.all(z['observed']==DIRECT_COLUMNS)
            coords,w = z['coords'],z['words']
        else:
            coords,w = observed(path)
    assert np.all(np.diff(coords)==1)
    return coords,w


def spectral_subset(reader,w,source):
    fields,_ = reader.extract(w,np.broadcast_to(DIRECT_COLUMNS,w.shape))
    rows = fields['row']
    spectrum = dct(h.core(source)[rows],type=4,norm='ortho',axis=1)
    bands = spectrum[:,80:128].reshape(-1,3,16)
    norm = np.linalg.norm(bands,axis=2)
    ok = (np.ptp(fields['profile'],axis=1)>1e-7) & (norm[:,1]>0)
    return rows[ok],fields['k'][ok],np.sqrt(fields['profile'][ok]),np.log(np.maximum(norm[ok]/4,1.0)),bands[ok,1]


def train(reader):
    registry = h.STUDIES/'rank-one-envelope/donors.json'
    assert digest(registry)=='d7863f8660d6a19e183f5dca7e9db400b2d8cce101dd085ca697a1be2e2d74cf'
    donors = h.get(registry)['sources']
    all_data = []
    rows = {}
    for name, rec in sorted(donors.items()):
        rate, src = wavfile.read(h.pinned(rec['protected']))
        assert rate==32000 and rec['seconds']==[240,292]
        w = np.load(h.pinned(rec['words']),mmap_mode='r')[:len(src)//640]
        true = np.memmap(h.pinned(rec['stock']),'<i2',mode='r')[:len(src)]
        ix,k,profile,logs,base = spectral_subset(reader,w,src)
        target = dct(h.core(true)[ix],type=4,norm='ortho',axis=1)[:,96:112]
        power = np.einsum('ij,ij->i',target,target)
        target_profile = np.divide(target**2,power[:,None],out=np.full(target.shape,1/16),where=power[:,None]>0)
        level = np.log(np.maximum(np.sqrt(power),1)/np.maximum(np.linalg.norm(base,axis=1),1))
        all_data.append((k,profile,logs,target_profile,level))
        rows[name] = len(ix)
    dataset = [np.concatenate(v) for v in zip(*all_data)]
    path = WORK/'donors.npz'
    np.savez_compressed(path,**dict(zip(('k','profile','logs','target_profile','log_ratio'),dataset)))
    return dict(donor_counts=rows,model_sha256=digest(path),registry_sha256=digest(registry))


def predict(database,k,q,context,base):
    result = {arm:np.empty(base.shape) for arm in ARMS}
    for pulses in (2,3):
        test = k == pulses
        if not test.any():
            continue
        donors = database['k']==pulses
        raw = database['logs'][donors]
        scale = .15/np.maximum(raw.std(axis=0),1.e-12)
        features = database['profile'][donors]
        bank = np.column_stack([features,raw*scale])
        means = database['target_profile'][donors]
        gains = database['log_ratio'][donors]
        present = q[test]
        for arm in ARMS:
            if arm=='matched':
                search_profiles = present
            elif arm=='rotated':
                search_profiles = np.roll(present,len(present)//2,axis=0)
            else:
                search_profiles = np.broadcast_to(features.mean(axis=0),present.shape)
            query = np.column_stack([search_profiles,context[test]*scale])
            # All profile distances in the context-only control are identical.
            train_view = bank if arm!='context' else bank[:,-3:]
            test_view = query if arm!='context' else query[:,-3:]
            chunks = []
            for start in range(0,len(query),64):
                d = cdist(test_view[start:start+64],train_view,'sqeuclidean')
                idx = np.argsort(d,axis=1,kind='stable')[:,:32]
                chunks.append(np.sqrt(means[idx].mean(axis=1))
                              *np.clip(np.exp(gains[idx].mean(axis=1)),.5,2)[:,None])
            prototype = np.vstack(chunks)
            result[arm][test] = np.sign(base[test])*np.linalg.norm(base[test],axis=1,keepdims=True)*prototype
    return result


def realize(target,baseline,rows,src):
    # Save only changed words, keeping the full-source resampler clock and edge taper.
    correction = np.zeros((len(src)//640,256))
    correction[rows,96:112] = .5*(target-baseline)
    core = dct(correction,type=4,norm='ortho',axis=1)
    delta = resample_poly(core.ravel(),5,2).reshape(-1,640)
    window = np.ones(640)
    window[:16] = np.sin(np.pi/2*(np.arange(16)+.5)/16)**2
    window[-16:] = window[:16][::-1]
    samples = np.rint(src.reshape(-1,640)[rows]+delta[rows]*window)
    clipped = int(((samples>32767)|(samples<-32768)).sum())
    return np.clip(samples,-32768,32767).astype('<i2'),clipped


def run():
    assert digest(HERE/'protocol.md')==PROTOCOL
    WORK.mkdir(parents=True,exist_ok=True)
    reader = Reader()
    fit = train(reader)
    prior = h.HERE/'sealed.json'
    reg = h.get(prior)['sources']
    assert len(reg)==17
    sources = {}
    with np.load(WORK/'donors.npz') as database:
        for name,meta in reg.items():
            coords,w = words_from_projection(h.pinned(meta['projection']))
            rate,src = wavfile.read(h.pinned(meta['files']['source']))
            assert rate==32000 and len(src)==640*len(coords) and src.dtype==np.int16
            rows,k,q,logs,base = spectral_subset(reader,w,src)
            if name=='nov28':
                with np.load(OUT/'nov28-cf32.npz') as z:
                    np.testing.assert_array_equal(coords[rows],z['native'])
                    np.testing.assert_allclose(q**2,z['profile'],rtol=1e-12)
            patches = dict(rows=rows)
            clipping = {}
            for arm,t in predict(database,k,q,logs,base).items():
                patches[arm],clipping[arm] = realize(t,base,rows,src)
            out = WORK/(name+'.npz')
            np.savez_compressed(out,**patches)
            sources[name] = dict(file=out.name,patch_sha256=digest(out), eligible=len(rows),clipping=clipping,
                                 source=meta['files']['source'],stock=meta.get('stock'))
    seal = dict(protocol_sha256=PROTOCOL,forecast_sha256=digest(Path(__file__)),
                previous_source_registry_sha256=digest(prior),fit=fit,sources=sources)
    h.save(HERE/'sealed.json',seal)


if __name__=='__main__':
    run()
