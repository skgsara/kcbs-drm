"""Evaluate the 16 held-out artists only after all signed forecasts have been frozen."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

from score_partials import forecasts, measure
from train import PIN, SOURCE, check, digest, records, save
from hashlib import sha256


def score(folder,pin,out):
    _,seal=forecasts(folder,pin)
    observations={}
    for row in records():
        if row['role']!='test':
            continue
        key=f"{row['track_id']:06d}"
        name='fma-'+key
        forecast=seal['sources'][name]
        if row['artist_id']!=forecast['artist_id'] or row['track_sha256']!=forecast['direct_archive_sha256']:
            raise ValueError('The forecast and test artist differ')
        with np.load(check(folder/forecast['file'],forecast['sha256']),allow_pickle=False) as z:
            waves={k:z[k] for k in ('base','candidate','shifted')}
        with np.load(check(SOURCE/'stock'/(key+'.npz'),row['track_sha256']),allow_pickle=False) as z:
            ref=z['stock'].ravel()
        if sha256(ref.tobytes()).hexdigest()!=row['stock_sha256']:
            raise ValueError('Stock comparison hash changed')
        measured=measure(waves,ref,stock=ref)
        observations[name]=dict(artist_id=row['artist_id'],genre=row['genre'],stock_pcm_sha256=row['stock_sha256'],
                                **measured)
    if len(observations)!=16 or len({r['artist_id'] for r in observations.values()})!=16:
        raise ValueError('Missing independent test artist')
    def gain(r,key):
        return r['arms']['candidate']['peaks']['f1']-r['arms'][key]['peaks']['f1']
    d={k:float(np.median([gain(r,k) for r in observations.values()])) for k in ['base','shifted']}
    save(out,dict(protocol_sha256=PIN,forecast_sha256=pin,model_sha256=seal['model_sha256'],
                  scorer_sha256=digest(Path(__file__)),artists=observations,
                  median_candidate_f1_minus=d,passes_both=all(v>0 for v in d.values())))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('forecast',type=Path)
    p.add_argument('pin')
    p.add_argument('new_result',type=Path)
    a=p.parse_args()
    score(a.forecast,a.pin,a.new_result)
