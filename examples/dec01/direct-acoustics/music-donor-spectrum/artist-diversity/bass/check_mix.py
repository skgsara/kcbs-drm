"""Score the frozen original and expanded spectra with identical bass synthesis."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare_artists import WORK, digest, write
from score_artists import ANCHOR, active, fit, full_distance, history, prior, read_mono, read_stock, spectra
from score_bass import BASS
from predict import periods


def measure(waves,reference,cd=False):
    y=reference.astype(float).ravel()
    keep=active(y)
    target=spectra(y)[keep]
    gain=1.
    if cd:
        original=spectra(waves['seven'].ravel())[keep]
        gain=float(np.sqrt((original[:,ANCHOR]**2).sum()/(target[:,ANCHOR]**2).sum()))
    truth=20*np.log10(1+gain*target[:,BASS])
    hz,strength,rms=periods(y,32000)
    reliable=(strength>=.55)&(rms>rms.max()*10**(-50/20))
    arms={}
    for name,data in waves.items():
        pcm=data.ravel()
        spec=20*np.log10(1+spectra(pcm)[keep][:,BASS])
        got=periods(pcm,32000)[0]
        cents=1200*abs(np.log2(got[reliable]/hz[reliable]))
        arms[name]=dict(full_db=full_distance(pcm,y*gain,keep),original_gain_db=full_distance(pcm,y,keep),
                        bass_db=float(np.mean(np.sqrt(np.mean((truth-spec)**2,axis=1)))),
                        period_hits=int(np.count_nonzero(cents<=100)),period_median_cents=float(np.median(cents)) if len(cents) else None,
                        rail_samples=int(np.isin(pcm,[-32768,32767]).sum()))
    return dict(words=len(hz),active=int(keep.sum()),reliable=int(reliable.sum()),reference_gain=gain,arms=arms)


def run(out):
    paths=[(WORK/'forecast',['seven','augmented']), (WORK/'bass-forecast',['seven_bass','augmented_bass'])]
    waves={}
    seals=[]
    for directory,names in paths:
        seal=directory/'forecast.json'
        seals.append(digest(seal))
        for k,v in json.loads(seal.read_bytes())['forecasts'].items():
            with np.load(fit.prior.verified(directory/v['file'],v['sha256'])) as src:
                waves.setdefault(k,{}).update({key:src[key] for key in names})
    groups={}
    other={}
    for r in json.loads((WORK/'stock/stock.json').read_bytes())['sources']:
        if r['role']=='test':
            name=f"fma-{r['track_id']:06d}"
            with np.load(fit.prior.verified(WORK/'stock'/f"{r['track_id']:06d}.npz",r['track_sha256'])) as z:
                groups[name]=measure(waves[name],z['stock'])
    a,b=read_stock()
    for name,ref,cuts in [('mixed-a',a,prior.MIXED_CUTS),('fresh-a',b,prior.FRESH_CUTS)]:
        for title,(lo,hi) in cuts.items():
            other[title]=measure({k:v[lo:hi] for k,v in waves[name].items()},ref[lo:hi])
    directory=WORK.parent/'music-period-trajectory/performance'
    meta=fit.load(directory/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    cd,_=read_mono(directory/'track01.flac')
    offset=2*meta['registration_clock']['cd_minus_radio_samples']
    rf={}
    for label,lo,sec in [('primary',120,5.2),('second',720,17.2)]:
        cuts={k:v[lo:lo+600] for k,v in waves['3205'].items()}
        first=offset+round(32000*sec)
        rf[label]=measure(cuts,cd[first:first+384000],True)
        if label=='primary':
            rf['historic']=measure(cuts,history())
            wavfile.write(out.parent/'3205-augmented-bass.wav',32000,cuts['augmented_bass'].ravel())
    def delta(r):
        return r['arms']['seven_bass']['full_db']-r['arms']['augmented_bass']['full_db']
    fma_gain=float(np.median([delta(r) for r in groups.values()]))
    other_gain=float(np.median([delta(r) for r in other.values()]))
    cd=rf['primary']['arms']
    hist=rf['historic']['arms']
    checks=dict(fma_spectral_gain=fma_gain>0,other_spectral_gain=other_gain>0,historical_gain=delta(rf['historic'])>0,
                primary_bass=cd['augmented_bass']['bass_db']<cd['augmented']['bass_db'],
                primary_period=cd['augmented_bass']['period_hits']>cd['augmented']['period_hits'],
                historical_tolerance=hist['augmented_bass']['full_db']<=hist['augmented']['full_db']+.15)
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),forecast_sha256=seals,evaluator_sha256=digest(Path(__file__)),
                   fma=groups,other=other,radio=rf,median_paired_gains_db=[fma_gain,other_gain],checks=checks,passes=all(checks.values())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    run(p.parse_args().output)
