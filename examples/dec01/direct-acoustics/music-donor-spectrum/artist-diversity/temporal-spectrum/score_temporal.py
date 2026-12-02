"""Compare three signed 10 ms model forecasts with fixed stock and CD reference clocks."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from data import HERE, OUT, WORK, checked, digest, write
sys.path.insert(0,str(HERE.parent/'bass'))
from check_mix import measure
from score_artists import active, fit, history, prior, read_mono, read_stock
from additional import EXTENDED, load_historical, spectral_rows


def load_waves(folder,manifest,key):
    row = manifest[key]
    with np.load(checked(folder/(key+'.npz'),row['sha256']),allow_pickle=False) as z:
        return {k:z[k] for k in ('baseline','temporal','shifted')}


def summaries(waves,truth,cd_previous=None):
    if cd_previous is None:
        keep = active(truth.ravel())
        win = np.hanning(640).astype('f4')
        def spectrum(data):
            words = data.astype('f4').reshape(-1,640)[keep]
            return 20*np.log10(1+abs(np.fft.rfft(words*win,axis=1)[:,1:160]))
        target = spectrum(truth)
        result = {}
        for k, data in waves.items():
            bins = spectrum(data)-target
            result[k] = dict(full_db=float(np.sqrt(np.mean(bins**2,axis=1)).mean()),
                             shape_db=float(np.sqrt(np.mean((bins-bins.mean(1,keepdims=True))**2,axis=1)).mean()))
        return dict(words=len(truth.ravel())//640,active=int(keep.sum()),arms=result)
    result = measure(dict(seven=cd_previous,**waves),truth,cd=True)
    del result['arms']['seven']
    return result


def run(out):
    directory = OUT/'forecasts'
    seal = directory/'forecasts.json'
    manifest = json.loads(seal.read_bytes())['forecasts']
    # Load and verify every signed forecast before opening scoring references.
    waves = {k:load_waves(directory,manifest,k) for k in manifest}
    fma = {}
    for r in json.loads((WORK/'stock/stock.json').read_bytes())['sources']:
        if r['role']=='test':
            key = f"fma-{r['track_id']:06d}"
            with np.load(checked(WORK/'stock'/f"{r['track_id']:06d}.npz",r['track_sha256']),allow_pickle=False) as z:
                fma[key] = summaries(waves[key],z['stock'])
    other = {}
    a,b = read_stock()
    for key,target,cuts in [('mixed-a',a,prior.MIXED_CUTS),('fresh-a',b,prior.FRESH_CUTS)]:
        for title,(lo,hi) in cuts.items():
            other[title] = summaries({k:v[lo:hi] for k,v in waves[key].items()},target[lo:hi])
    perf = WORK.parent/'music-period-trajectory/performance'
    cd,_ = read_mono(perf/'track01.flac')
    meta = fit.load(perf/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    offset = 2*meta['registration_clock']['cd_minus_radio_samples']
    ledger = json.loads((WORK/'forecast/forecast.json').read_bytes())['forecasts']['3205']
    with np.load(checked(WORK/'forecast'/ledger['file'],ledger['sha256']),allow_pickle=False) as z:
        seven = z['seven']
    radio = {}
    for label,lo,sec in [('primary',120,5.2),('second',720,17.2)]:
        ix = slice(lo,lo+600)
        source = {k:v[ix] for k,v in waves['3205'].items()}
        first = offset+round(32000*sec)
        radio[label] = summaries(source,cd[first:first+384000],seven[ix])
        if label=='primary':
            radio['historical'] = summaries(source,history())
            wavfile.write(out.parent/'temporal-primary.wav',32000,source['temporal'].ravel())
    def gains(r):
        a=r['arms']
        return a['baseline']['full_db']-a['temporal']['full_db']
    fh = float(np.median([gains(r) for r in fma.values()]))
    oh = float(np.median([gains(r) for r in other.values()]))
    historical = radio['historical']['arms']
    primary = radio['primary']['arms']
    measured = json.loads((HERE.parent/'bass/results.json').read_bytes())['radio']['historic']['arms']['augmented_bass']['full_db']
    if abs(historical['baseline']['full_db']-measured)>.0001:
        raise ValueError('Production historical score changed')
    checks = dict(primary_gain_db=gains(radio['historical'])>=.1,better_than_shift=historical['temporal']['full_db']<historical['shifted']['full_db'],
                  fma=fh>0,other=oh>0,both_cds=all(gains(radio[k])>0 for k in ('primary','second')),
                  acoustic_period_retained=primary['temporal']['period_hits']>=.95*primary['baseline']['period_hits'])
    runs = json.loads((EXTENDED/'results.json').read_bytes())['primary_passages']
    with TemporaryDirectory() as d:
        original = load_historical(Path(d)/'reference.npz')
    extra = {}
    indices = [np.arange(*r['ledger_frames']) for r in runs]
    for label,ix in zip(['21.00-22.00','27.00-27.92','pooled'],indices+[np.concatenate(indices)],strict=True):
        if not original['good'][ix].all():
            raise ValueError('Unsupported comparison word')
        w = original['ids'][ix]-2631293280
        err = spectral_rows({k:v[w] for k,v in waves['3205'].items()},original['pcm'][ix])
        extra[label] = dict(evidence=dict(Counter(original['classes'][ix].tolist())),lsd_db={k:float(v.mean()) for k,v in err.items()})
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),forecast_sha256=digest(seal),scorer_sha256=digest(Path(__file__)),
                   radio=radio,additional=extra,median_paired_db=dict(fma=fh,other=oh),fma=fma,other=other,checks=checks,passed=all(checks.values())))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('receipt',type=Path)
    run(p.parse_args().receipt)
