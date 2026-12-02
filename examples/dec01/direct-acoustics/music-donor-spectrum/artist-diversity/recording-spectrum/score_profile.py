"""Evaluate registered recording-conditioned spectra on fresh artists and fixed broadcast clocks."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from fresh import HERE, OUT, WORK, digest, write
from artist_runtime import checked
sys.path.insert(0,str(HERE.parent/'temporal-spectrum'))
from score_temporal import fit, history, prior, read_mono, read_stock, summaries


def run(out):
    folder=OUT/'forecasts'
    seal=folder/'forecasts.json'
    ledger=json.loads(seal.read_bytes())['forecasts']
    waves={}
    for name,r in ledger.items():
        with np.load(checked(folder/(name+'.npz'),r['sha256']),allow_pickle=False) as z:
            waves[name]={k:z[k] for k in z}
    cohorts={}
    for key,rows,directory,role,prefix in [
        ('new',json.loads((OUT/'sources.json').read_bytes())['sources'],OUT/'stock','new_test','new-'),
        ('old',json.loads((WORK/'stock/stock.json').read_bytes())['sources'],WORK/'stock','test','fma-')]:
        measures={}
        for r in rows:
            if r['role']!=role:
                continue
            name=f"{r['track_id']:06d}"
            with np.load(checked(directory/(name+'.npz'),r['track_sha256']),allow_pickle=False) as z:
                measures[name]=summaries(waves[prefix+name],z['stock'])
        cohorts[key]=measures
    other={}
    a,b=read_stock()
    for n,v,cuts in [('mixed-a',a,prior.MIXED_CUTS),('fresh-a',b,prior.FRESH_CUTS)]:
        for title,(lo,hi) in cuts.items():
            other[title]=summaries({k:s[lo:hi] for k,s in waves[n].items()},v[lo:hi])
    cohorts['other']=other
    previous=json.loads((WORK/'forecast/forecast.json').read_bytes())['forecasts']['3205']
    with np.load(checked(WORK/'forecast'/previous['file'],previous['sha256']),allow_pickle=False) as z:
        seven=z['seven']
    directory=WORK.parent/'music-period-trajectory/performance'
    cd,_=read_mono(directory/'track01.flac')
    clock=2*fit.load(directory/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')['registration_clock']['cd_minus_radio_samples']
    radio={}
    for label,lo,sec in [('primary',120,5.2),('second',720,17.2)]:
        sel=slice(lo,lo+600)
        data={k:s[sel] for k,s in waves['3205'].items()}
        where=clock+round(sec*32000)
        radio[label]=summaries(data,cd[where:where+384000],seven[sel])
        if label=='primary':
            radio['historical']=summaries(data,history())
    archive=WORK.parent/'nov19-received-period/reference/170940-audio.wav'
    checked(archive,'5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18')
    data,rate=sf.read(archive,start=42*48000,stop=52*48000,always_2d=True)
    if rate!=48000:
        raise ValueError('Unexpected archive rate')
    start=2198*640-42*32000
    target=resample_poly(data.mean(1),2,3)[start:start+300*640]*32768
    radio['duet']=summaries(waves['duet'],target,waves['duet']['baseline'])
    def gain(row,base='baseline'):
        return row['arms'][base]['full_db']-row['arms']['conditioned']['full_db']
    med={name:{k:float(np.median([gain(r,k) for r in values.values()])) for k in ('baseline','shuffled')}
         for name,values in cohorts.items()}
    cdarms=radio['primary']['arms']
    checks=dict(cohorts=all(v['baseline']>0 for v in med.values()),fresh_correct_pairing=med['new']['shuffled']>0,
                primary_historic=gain(radio['historical'])>=.1,radio_correct_pairing=gain(radio['historical'],'shuffled')>0,
                independent_performances=all(gain(radio[k])>0 for k in ('primary','second','duet')),
                preserves_primary_periods=cdarms['conditioned']['period_hits']>=.95*cdarms['baseline']['period_hits'])
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),seal_sha256=digest(seal),
         medians=med,cohorts=cohorts,radio=radio,checks=checks,passes=all(checks.values())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('result',type=Path)
    run(p.parse_args().result)
