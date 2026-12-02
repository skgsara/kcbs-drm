"""Score within-band forecasts on the original benchmarks and a distinct duet broadcast."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from data import OUT, WORK, checked, digest, write
from score_temporal import fit, history, prior, read_mono, read_stock, summaries


def run(out):
    root=OUT/'within-band'
    pinbook=root/'forecasts.json'
    ledger=json.loads(pinbook.read_bytes())['forecasts']
    waves={}
    for name,r in ledger.items():
        with np.load(checked(root/(name+'.npz'),r['sha256']),allow_pickle=False) as z:
            waves[name]={k:z[k] for k in z}
    groups={}
    roster=json.loads((WORK/'stock/stock.json').read_bytes())['sources']
    for row in roster:
        if row['role']=='test':
            n=f"{row['track_id']:06d}"
            with np.load(checked(WORK/'stock'/(n+'.npz'),row['track_sha256']),allow_pickle=False) as z:
                groups[n]=summaries(waves['fma-'+n],z['stock'])
    other={}
    a,b=read_stock()
    for n,v,cuts in [('mixed-a',a,prior.MIXED_CUTS),('fresh-a',b,prior.FRESH_CUTS)]:
        for title,(lo,hi) in cuts.items():
            other[title]=summaries({k:s[lo:hi] for k,s in waves[n].items()},v[lo:hi])
    old=json.loads((WORK/'forecast/forecast.json').read_bytes())['forecasts']['3205']
    with np.load(checked(WORK/'forecast'/old['file'],old['sha256']),allow_pickle=False) as z:
        seven=z['seven']
    perf=WORK.parent/'music-period-trajectory/performance'
    cd,_=read_mono(perf/'track01.flac')
    cdclock=2*fit.load(perf/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')['registration_clock']['cd_minus_radio_samples']
    radio={}
    for label,lo,sec in [('primary',120,5.2),('second',720,17.2)]:
        sel=slice(lo,lo+600)
        data={k:v[sel] for k,v in waves['3205'].items()}
        start=cdclock+round(sec*32000)
        radio[label]=summaries(data,cd[start:start+384000],seven[sel])
        if label=='primary':
            radio['historic']=summaries(data,history())
    file=WORK.parent/'nov19-received-period/reference/170940-audio.wav'
    # This is the lossless extracted media stream used by the earlier registration.
    checked(file.with_name('170940.mp4'),'8a5a166df07f25659a314c49d4c696b558e895557642aeda616a2e6820f0fcc1')
    checked(file,'5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18')
    archive,rate=sf.read(file,always_2d=True)
    if rate!=48000 or archive.shape!=(12122448,2):
        raise ValueError('Different archival performance')
    # Convolve sufficient neighboring samples before cropping the six-second test.
    lo,hi=42*rate,52*rate
    ref=resample_poly(archive[lo:hi].mean(1),2,3)*32768
    duet={}
    for word in (2197,2198,2199):
        first=word*640-42*32000
        target=ref[first:first+300*640]
        result=summaries(waves['duet'],target,waves['duet']['baseline'])
        shapes=summaries(waves['duet'],target*result['reference_gain'])
        for k,v in result['arms'].items():
            v['shape_db']=shapes['arms'][k]['shape_db']
        duet[f'{word/50:.2f}']=result
    def gain(row):
        return row['arms']['baseline']['full_db']-row['arms']['detail']['full_db']
    med={name:float(np.median([gain(v) for v in data.values()])) for name,data in [('fma',groups),('other',other)]}
    historic=radio['historic']['arms']
    cdarms=radio['primary']['arms']
    checks=dict(primary_gain=gain(radio['historic'])>=.10,displaced=historic['detail']['full_db']<historic['shifted']['full_db'],
                cds=all(gain(radio[k])>0 for k in ('primary','second')),fma=med['fma']>0,other=med['other']>0,
                duet=gain(duet['43.96'])>0,period=cdarms['detail']['period_hits']>=.95*cdarms['baseline']['period_hits'])
    rails={name:{k:int(np.isin(v,[-32768,32767]).sum()) for k,v in item.items()} for name,item in waves.items()}
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),forecast_sha256=digest(pinbook),
                   duet_archive_wav_sha256=digest(file),radio=radio,duet=duet,median_paired_db=med,fma=groups,other=other,
                   pcm_rails=rails,checks=checks,passed=all(checks.values())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('receipt',type=Path)
    run(p.parse_args().receipt)
