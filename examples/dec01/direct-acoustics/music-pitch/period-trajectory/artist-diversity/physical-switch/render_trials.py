"""Produce all signed waveforms before assessing new and previous comparisons."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits
import hybrid as h
from sources import PIN, W
r=h.r

spec=spec_from_file_location('enrolled_artist_forecast',h.HERE.parent/'forecast.py')
old=module_from_spec(spec)
spec.loader.exec_module(old)
PREVIOUS='b734e594c071ffa2ae344c7429bdcf9161ad15cc3224df0973a610671c77110a'
ARMS=('deployed','diverse','hybrid','shifted')

def all_sources(assets,fresh):
    yield from old.cases((*assets[:2],None))
    for row in fresh['sources']:
        label=f"{row['track_id']:06d}"
        path=r.checked(W/'native'/(label+'.npz'),row['native_sha256'])
        with np.load(path,allow_pickle=False) as z:
            words=z['words']
        coords=np.arange(90_000_000,90_000_000+len(words))
        coarse=np.concatenate(list(h.artist.synthesize(words,coords,(*assets[:2],None))))
        yield 'virgin-'+label,coords,words,row['native_sha256'],coarse

def run():
    r.checked(h.HERE/'protocol.md',PIN)
    prior=r.read(r.WORK/'forecasts/forecasts.json',PREVIOUS)['forecast_roster']
    fresh=json.loads((W/'sources.json').read_bytes())
    if fresh['protocol_sha256']!=PIN or fresh['registration_sha256']!=r.digest(W/'registered.json'):
        raise ValueError('Wrong fresh cohort')
    folder=W/'forecasts'
    folder.mkdir(exist_ok=False)
    assets=h.load()
    rows={}
    for name,coords,words,pin,base in all_sources(assets,fresh):
        candidates=h.sequences(words,assets[2],assets[4])
        flags=candidates.pop('support')
        shifted=np.roll(candidates['hybrid'],100)
        ranges=old.ranges(name,len(words))
        for lo,hi in ranges.values():
            shifted[lo:hi]=np.roll(candidates['hybrid'][lo:hi],100)
        candidates['shifted']=shifted
        targets=h.artist.bass.predict(words,assets[3])
        arrays={'support':flags}
        clips={}
        for key in ARMS:
            seq=candidates[key]
            tone=np.concatenate([v for _,v in r.physical.sonification(seq)])
            chunks=list(h.artist.bass.chunks(base.ravel(),r.physical.HZ[seq],targets))
            audio=np.concatenate([v for _,v,_ in chunks])
            clips[key]=int(sum(k for _,_,k in chunks))
            arrays.update({key+'_sequence':seq,key+'_tone':tone,key+'_audio':audio})
        if name in prior:
            archive=r.checked(r.WORK/'forecasts'/(name+'.npz'),prior[name]['sha256'])
            with np.load(archive,allow_pickle=False) as ref:
                for key in ('support',*(k+'_'+kind for k in ('deployed','diverse') for kind in ('sequence','tone','audio'))):
                    np.testing.assert_array_equal(ref[key],arrays[key])
        dest=folder/(name+'.npz')
        np.savez_compressed(dest,**arrays)
        rows[name]=dict(sha256=r.digest(dest),native_origin=int(coords[0]),frames=len(words),score_extents=ranges,
            direct_source_sha256=pin,words_sha256=sha256(words.tobytes()).hexdigest(),preclip=clips)
        print(name,flush=True)
    if len(rows)!=len(prior)+len(fresh['sources']):
        raise ValueError('Incomplete hybrid study panel')
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if rows[a]['sha256']!=rows[b]['sha256']:
            raise ValueError('Independent transmit filler or RF differs')
    r.write(folder/'seal.json',dict(protocol_sha256=PIN,prior_forecasts_sha256=PREVIOUS,correction_weights_sha256=h.CORRECTION,
        new_artist_registration_sha256=fresh['registration_sha256'],new_encoded_sha256=r.digest(W/'sources.json'),
        hybrid_sha256=r.digest(h.HERE/'hybrid.py'),forecast_sha256=r.digest(Path(__file__)),sources=rows))

if __name__=='__main__':
    with threadpool_limits(1):
        run()
