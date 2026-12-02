"""Combine previously frozen broadband forecasts with fixed bass and period models."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forecast_artists import inputs
from prepare_artists import WORK, digest, write
import artist_runtime as runtime


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    native,bass=runtime.bass_models()
    directory=WORK/'forecast'
    ledger=json.loads((directory/'forecast.json').read_bytes())['forecasts']
    records={}
    for name,coords,words,pin in inputs():
        r=ledger[name]
        with np.load(runtime.checked(directory/r['file'],r['sha256'])) as z:
            np.testing.assert_array_equal(coords,z['coordinates'])
            old,new=z['seven'],z['augmented']
        f=runtime.period.HZ[runtime.period.infer(words,native)[0]]
        target=runtime.bass.predict(words,bass)
        waves={}
        for key,base in [('seven_bass',old),('augmented_bass',new)]:
            chunks=list(runtime.bass.chunks(base.ravel(),f,target))
            waves[key]=np.concatenate([x[1] for x in chunks]).reshape(-1,640)
        dest=out/(name+'.npz')
        np.savez_compressed(dest,**waves)
        records[name]=dict(sha256=digest(dest),file=dest.name,source_sha256=pin)
        print(name,flush=True)
    for a,b in [('3205','6140'),('fresh-a','fresh-b'),('mixed-a','mixed-b')]:
        if records[a]['sha256']!=records[b]['sha256']:
            raise ValueError('Independent bass waveforms differ')
    write(out/'forecast.json',dict(protocol_sha256=digest(HERE/'protocol.md'),renderer_sha256=digest(Path(__file__)),
                                  broadband_forecasts_sha256=digest(directory/'forecast.json'),forecasts=records))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_dir',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().fresh_dir)
