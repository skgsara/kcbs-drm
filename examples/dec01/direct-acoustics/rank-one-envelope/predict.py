"""Freeze candidate, mode-plus-carrier and shuffled waveforms using only source-local receiver inputs."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import envelope as h

HOME=h.HERE.parent
SOURCE='daced22cf3095798b4baca996d0d5158d88cfd3215a86e7988a63a497788ca0f'
HEADROOM='a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce'
FIT='1d448fca1e86939494a315b25bc7a856f21397c301b23e8c086af4749ae52745'
ARMS=('protected','common','candidate','shuffled')


def model():
    f=h.read(h.check(h.WORK/'fit.json',FIT))
    assert (f['protocol_sha256']==h.PROTO and f['clock_sha256']==h.CLOCK
            and f['renderer_sha256']==h.digest(h.HERE/'envelope.py'))
    with np.load(h.check(h.WORK/'model.npz',f['model_sha256']),allow_pickle=False) as z:
        v=z['direction']
        models={n:{k[len(n)+1:]:z[k] for k in z.files if k.startswith(n+'_')} for n in ('common','direct')}
    return v,f['dose'],models


def standard_registry():
    people=h.read(h.check(HOME/'korean-contrast-abx/sources.json',SOURCE))['held_out']
    released=h.read(h.check(h.FIELD/'contextual-speech/waveform-objective/headroom/forecasts.json',HEADROOM))['sources']['nov28']['candidate']
    return {n:dict(protected=p['protected'],projection=p['projection']) for n,p in people.items()}|{'nov28':
        dict(protected=released,projection={'path':'work/dec02-spectrum/acoustic-codec/receive/native/transport/direct-slots.npz',
        'sha256':'a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e'})}


def read_inputs(r):
    p=h.check(h.ROOT/r['protected']['path'],r['protected']['sha256'])
    rate,pcm=wavfile.read(p,mmap=True)
    if 'words' in r:
        item=r['words']
        words=np.load(h.check(h.ROOT/item['path'],item['sha256']),allow_pickle=False)
    else:
        item=r['projection']
        path=h.check(h.ROOT/item['path'],item['sha256'])
        with np.load(path,allow_pickle=False) as z:
            if 'words' in z:
                coords,words=z['coords'],z['words']
                if not np.array_equal(z['observed'],np.broadcast_to(h.DIRECT,words.shape)):
                    raise ValueError('Unknown directly observed field')
            else:
                sys.path.insert(0,str(h.ROOT/'scripts'))
                from estimate_kcbs_speech import observed
                coords,words=observed(path)
            if np.any(np.diff(coords)!=1):
                raise ValueError('Discontinuous source grid')
    if rate!=32000 or len(pcm)!=len(words)*640 or np.any(words[:,~h.DIRECT]):
        raise ValueError('Incomplete forecast input')
    return pcm,words,p


def forecast(name,r):
    v,dose,models=model()
    pcm,w,path=read_inputs(r)
    x,y=h.design(w,h.bands(pcm))
    common=h.predict(x,models['common'])
    direct=h.predict(np.column_stack((x,y)),models['direct'])
    shuffled=h.permute(direct,w[:,0])
    dest=h.WORK/'out'/name
    dest.mkdir(parents=True,exist_ok=False)
    files=dict(protected={'path':str(path.relative_to(h.ROOT)),'sha256':h.digest(path),'samples':len(pcm),'clipped':0})
    for arm,a in [('common',common),('candidate',direct),('shuffled',shuffled)]:
        signed,n=h.render(pcm,a,v,dose)
        p=dest/(arm+'.wav')
        wavfile.write(p,32000,signed)
        files[arm]=dict(path=str(p.relative_to(h.ROOT)),sha256=h.digest(p),samples=len(signed),clipped=n)
    p=dest/'coordinates.npz'
    np.savez(p,common=common,direct=direct,shuffled=shuffled)
    row=dict(protocol_sha256=h.PROTO,fit_sha256=FIT,renderer_sha256=h.digest(Path(__file__)),n_words=len(w),
             files=files,coordinates={'path':str(p.relative_to(h.ROOT)),'sha256':h.digest(p)},input=r)
    h.save(dest/'receipt.json',row)
    print(name,len(w),flush=True)


def air_registry():
    # Source-only reference filtering and actual IQ transmissions were separately sealed.
    reg=h.read(h.WORK/'aircheck-inputs.json')
    return {n:{k:row[k] for k in ('protected','words')} for n,row in reg['admitted'].items()}


def seal():
    sources={}
    for n,r in (standard_registry()|air_registry()).items():
        d=h.read(h.WORK/'out'/n/'receipt.json')
        if (d['input']!=r or d['fit_sha256']!=FIT or d['protocol_sha256']!=h.PROTO
                or d['renderer_sha256']!=h.digest(Path(__file__)) or set(d['files'])!=set(ARMS)):
            raise ValueError('Changed input or receipt for '+n)
        h.check(h.ROOT/d['coordinates']['path'],d['coordinates']['sha256'])
        for item in d['files'].values():
            h.check(h.ROOT/item['path'],item['sha256'])
        sources[n]=d
    h.save(h.WORK/'forecasts.json',dict(protocol_sha256=h.PROTO,fit_sha256=FIT,renderer_sha256=h.digest(Path(__file__)),
           aircheck_sha256=h.digest(h.WORK/'aircheck-inputs.json'),sources=sources))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('standard','aircheck','seal'))
    args=parser.parse_args()
    with threadpool_limits(1):
        if args.stage=='seal':
            seal()
        else:
            for n,r in (standard_registry() if args.stage=='standard' else air_registry()).items():
                forecast(n,r)
