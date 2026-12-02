"""Freeze one set of signed oscillator and broadband forecasts using only receiver words."""
from hashlib import sha256
import json
import sys

import numpy as np
from threadpoolctl import threadpool_limits
import runtime as r

sys.path.insert(0,str(r.PREV))
from forecast_artists import inputs
import artist_runtime as artist
from estimate_kcbs_speech import observed

COARSE='b194ec7845e934ad6ebcc3870d65871aa40df485709ce095c17be11d5336b578'
BASELINES='28e5557e4d267cbd84cd05bf3d15829dfe629008ccc5f263f48b13e11f4d097d'
DUET='c43238d1e7d61b6cf2c52c0dedf91d8c141e8f6f971586bd6a5e05b20f23abea'
ARMS=('deployed','matched','diverse','shifted')
MIXED={'quartet':(0,620),'djembe':(1180,1620),'choir':(2440,3180),'nocturne':(3560,4100)}
FRESH={k:(1000*i,1000*(i+1)) for i,k in enumerate(('harpsichord','saxophone','marimba','mandolin'))}

def cases(assets):
    coarse=r.read(r.ART/'forecast/forecast.json',COARSE)['forecasts']
    for name,coords,words,pin in inputs():
        row=coarse[name]
        with np.load(r.checked(r.ART/'forecast'/row['file'],row['sha256']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['coordinates'],coords)
            broad=z['augmented']
        yield name,coords,words,pin,broad
    meta=r.read(r.ART/'temporal/within-band/forecasts.json',DUET)['forecasts']['duet']
    pin=meta['source_sha256']
    coords,words=observed(r.checked(r.BASE/'nov19-received-period/fixed-clock/170940/observed.npz',pin))
    np.testing.assert_array_equal(coords,np.arange(2597253360,2597253660))
    yield 'duet',coords,words,pin,np.concatenate(list(artist.synthesize(words,coords,assets)))
    for row in r.read(r.ART/'recording-spectrum/sources.json',r.NEW)['sources']:
        label=f"{row['track_id']:06d}"
        with np.load(r.checked(r.ART/'recording-spectrum/native'/(label+'.npz'),row['native_sha256']),allow_pickle=False) as z:
            words=z['words']
        coords=np.arange(90_000_000,90_000_000+len(words))
        yield 'new-'+label,coords,words,row['native_sha256'],np.concatenate(list(artist.synthesize(words,coords,assets)))

def ranges(name,n):
    if name in ('3205','6140'):
        return {'primary':(120,720),'second':(720,1320)}
    if name.startswith('mixed-'):
        return MIXED
    if name.startswith('fresh-'):
        return FRESH
    return {name:(0,n)}

def predict():
    r.checked(r.HERE/'protocol.md',r.PROTOCOL)
    fit=json.loads((r.WORK/'fit.json').read_bytes())
    if fit['protocol_sha256']!=r.PROTOCOL or fit['runtime_sha256']!=r.digest(r.HERE/'runtime.py'):
        raise ValueError('Changed frozen training protocol')
    nets={}
    for key,row in fit['fits'].items():
        with np.load(r.checked(r.WORK/row['file'],row['sha256']),allow_pickle=False) as z:
            nets[key]={k:z[k] for k in z}
    baseline=r.read(r.ART/'recording-spectrum/forecasts/forecasts.json',BASELINES)['forecasts']
    folder=r.WORK/'forecasts'
    folder.mkdir(exist_ok=False)
    forest,bass=artist.bass_models()
    rows={}
    for name,coords,words,pin,broad in cases((artist.refine.baseline.load_model(),artist.model(),None)):
        if not np.all(np.diff(coords)==1):
            raise ValueError('Unexpected native discontinuity')
        x,support,allowed=r.physical.design(words)
        old=r.physical.probabilities(x,forest)
        offset=np.where(allowed,0.,np.log(.04))
        scores=np.log(np.maximum(old,1e-5))+offset
        periods={k:r.viterbi(r.prediction(x,scores,v)) for k,v in nets.items()}
        shipped=r.physical.infer(words,forest)
        periods['deployed']=shipped[0]
        np.testing.assert_array_equal(support,shipped[2])
        shifted=np.roll(periods['diverse'],100)
        crops=ranges(name,len(words))
        for lo,hi in crops.values():
            shifted[lo:hi]=np.roll(periods['diverse'][lo:hi],100)
        periods['shifted']=shifted
        arr={'support':support}
        target=artist.bass.predict(words,bass)
        clips={}
        earlier=baseline[name]
        archive=r.checked(r.ART/'recording-spectrum/forecasts'/(name+'.npz'),earlier['sha256'])
        for arm in ARMS:
            sequence=periods[arm]
            tone=np.concatenate([v for _,v in r.physical.sonification(sequence)])
            pieces=list(artist.bass.chunks(broad.reshape(-1),r.physical.HZ[sequence],target))
            signed=np.concatenate([v for _,v,_ in pieces])
            if arm=='deployed':
                with np.load(archive,allow_pickle=False) as z:
                    np.testing.assert_array_equal(signed,z['baseline'])
            arr[arm+'_sequence']=sequence
            arr[arm+'_tone']=tone
            arr[arm+'_audio']=signed
            clips[arm]=sum(n for _,_,n in pieces)
        dest=folder/(name+'.npz')
        np.savez_compressed(dest,**arr)
        rows[name]=dict(sha256=r.digest(dest),source_sha256=pin,direct_sha256=sha256(words.tobytes()).hexdigest(),
                        first_native=int(coords[0]),frames=len(words),score_extents=crops,clipped=clips)
        print(name,flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if rows[a]['sha256']!=rows[b]['sha256']:
            raise ValueError('Independent receiver/filler forecasts disagree')
    r.write(folder/'forecasts.json',dict(protocol_sha256=r.PROTOCOL,training_sha256=r.digest(r.WORK/'fit.json'),
        predictor_sha256=r.digest(r.HERE/'forecast.py'),prior_model_sha256=r.MODEL,previous_bass_baselines=BASELINES,
        forecast_roster=rows))

if __name__=='__main__':
    with threadpool_limits(1):
        predict()
