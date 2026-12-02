"""Score frozen seven-source and expanded-source waveforms against reference-only audio."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from prepare_artists import HERE, WORK, digest, write
sys.path.insert(0,str(HERE.parents[1]/'music-pitch/period-trajectory/bass-synthesis'))
from score_bass import ANCHOR, active, full_distance, history, prior, read_mono, read_stock, spectra
from forecast_bass import fit

ARMS=('seven','augmented','blend')


def scores(waves, ref, external=False):
    target=np.asarray(ref,dtype=float).ravel()
    mask=active(target)
    gain=1.
    if external:
        base_spec=spectra(waves['seven'].ravel())[mask][:,ANCHOR]
        ref_spec=spectra(target)[mask][:,ANCHOR]
        gain=float(np.sqrt((base_spec**2).sum()/(ref_spec**2).sum()))
    out={}
    for k,y in waves.items():
        out[k]=dict(lsd_db=full_distance(y,target*gain,mask),original_gain_lsd_db=full_distance(y,target,mask),
                    signed_rail_samples=int(np.isin(y,[-32768,32767]).sum()))
    return dict(active_words=int(mask.sum()),words=len(mask),reference_gain=gain,arms=out)


def run(forecasts,out):
    seal=json.loads((forecasts/'forecast.json').read_bytes())
    # Verify every emitted forecast before any offline music reference is read.
    waves={}
    for n,r in seal['forecasts'].items():
        with np.load(fit.prior.verified(forecasts/r['file'],r['sha256'])) as z:
            waves[n]={k:z[k] for k in ARMS}
    controls={}
    held={}
    roster=json.loads((WORK/'stock/stock.json').read_bytes())['sources']
    for r in roster:
        if r['role']!='test':
            continue
        name=f"fma-{r['track_id']:06d}"
        with np.load(fit.prior.verified(WORK/'stock'/f"{r['track_id']:06d}.npz",r['track_sha256'])) as z:
            held[name]=dict(genre=r['genre'],**scores(waves[name],z['stock']))
    mixed,fresh=read_stock()
    for name,ref,cuts in [('mixed-a',mixed,prior.MIXED_CUTS),('fresh-a',fresh,prior.FRESH_CUTS)]:
        for item,(lo,hi) in cuts.items():
            controls[item]=scores({k:v[lo:hi] for k,v in waves[name].items()},ref[lo:hi])
    stock=history()
    directory=WORK.parent/'music-period-trajectory/performance'
    meta=fit.load(directory/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    cd,_=read_mono(directory/'track01.flac')
    offset=2*meta['registration_clock']['cd_minus_radio_samples']
    radio={}
    for label,lo,sec in [('primary',120,5.2),('second',720,17.2)]:
        chunk={k:v[lo:lo+600] for k,v in waves['3205'].items()}
        a=offset+round(sec*32000)
        radio[label]=scores(chunk,cd[a:a+384000],external=True)
        if label=='primary':
            radio['historical']=scores(chunk,stock)
            wavfile.write(out.parent/'3205-augmented-artist-estimate.wav',32000,chunk['augmented'].ravel())
    actual=radio['historical']['arms']['seven']['lsd_db']
    if abs(actual-9.62377)>.0001:
        raise ValueError(f'full-context receiver failed to reproduce registered baseline {actual}')
    def gain(r,k):
        return r['arms']['seven']['lsd_db']-r['arms'][k]['lsd_db']
    med={}
    for k in ('augmented','blend'):
        genre_gains={g:float(np.median([gain(r,k) for r in held.values() if r['genre']==g])) for g in sorted({r['genre'] for r in held.values()})}
        gains=dict(fma=float(np.median([gain(r,k) for r in held.values()])),
                   other_music=float(np.median([gain(r,k) for r in controls.values()])),
                   fma_by_genre=genre_gains,radio={label:gain(r,k) for label,r in radio.items()})
        g=gains['radio']
        gains['passes']=gains['fma']>0 and gains['other_music']>0 and g['historical']>0 and g['primary']>0 and g['second']>=-.10
        med[k]=gains
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),forecast_sha256=digest(forecasts/'forecast.json'),
                   scorer_sha256=digest(Path(__file__)),fma=held,other_music=controls,radio=radio,gains_db=med))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecasts',type=Path)
    p.add_argument('result',type=Path)
    a=p.parse_args()
    run(a.forecasts,a.result)
