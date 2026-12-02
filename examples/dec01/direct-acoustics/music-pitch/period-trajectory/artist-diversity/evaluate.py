"""Score sealed repeat-rate estimates, actual signed tones and broadband waveforms."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits
import runtime as r
ARMS=('deployed','matched','diverse','shifted')
COARSE='b194ec7845e934ad6ebcc3870d65871aa40df485709ce095c17be11d5336b578'

sys.path.insert(0,str(r.PREV/'bass'))
from check_mix import ANCHOR, active, full_distance, history, periods, prior, read_mono, read_stock, spectra

MIXED=prior.MIXED_CUTS
FRESH=prior.FRESH_CUTS

def material(folder, rows, key):
    record=rows[key]
    with np.load(r.checked(folder/(key+'.npz'),record['sha256']),allow_pickle=False) as z:
        return {k:z[k] for k in z}

def distances(f, target, valid):
    error=1200*abs(np.log2(f[valid]/target[valid]))
    n=len(error)
    hits=int(np.sum(error<=100))
    return dict(words=n,hits=hits,accuracy=hits/n if n else None,
                median_absolute_cents=float(np.median(error)) if n else None)

def assess(forecast, truth, previous=None):
    truth=np.asarray(truth,float).ravel()
    target,strength,amplitude=periods(truth,32000)
    good=(strength>=.55)&(amplitude>max(amplitude)*10**(-50/20))
    masks={'reliable':good,'reliable_tcx':good&forecast['support']}
    keep=active(truth)
    gain=1.
    if previous is not None:
        base=spectra(np.ravel(previous))[keep]
        ref=spectra(truth)[keep]
        gain=float(np.sqrt((base[:,ANCHOR]**2).sum()/(ref[:,ANCHOR]**2).sum()))
    arms={}
    for arm in ARMS:
        audio=forecast[arm+'_audio'].ravel()
        tone=forecast[arm+'_tone'].ravel()
        if not len(tone)==len(audio)==len(truth) or tone.dtype!=np.int16 or audio.dtype!=np.int16:
            raise ValueError('Incorrect output clock or sample representation')
        hz=r.physical.HZ[forecast[arm+'_sequence']]
        heard=periods(audio,32000)[0]
        pure=periods(tone,32000)[0]
        arms[arm]=dict(full_db=full_distance(audio,truth*gain,keep),unscaled_full_db=full_distance(audio,truth,keep),
            waveform_rail_samples=int(np.count_nonzero((audio==-32768)|(audio==32767))),
            tone_rail_samples=int(np.count_nonzero((tone==-32768)|(tone==32767))),
            **{key:{mode:distances(y,target,mask) for mode,y in [('sequence',hz),('oscillator',pure),('broadband',heard)]}
               for key,mask in masks.items()})
    return dict(frames=len(good),active_full=int(keep.sum()),reference_gain=gain,reliable=int(good.sum()),
        certified=int(forecast['support'].sum()),reliable_certified=int((good&forecast['support']).sum()),arms=arms)

def summarise(records):
    rng=np.random.default_rng(2026120326)
    res={}
    n=len(records)
    for representation in ('sequence','oscillator','broadband','full_db'):
        res[representation]={}
        for other in ('deployed','matched','shifted'):
            diffs=[]
            for row in records.values():
                a=row['arms']
                if representation=='full_db':
                    diffs.append(a[other]['full_db']-a['diverse']['full_db'])
                elif row['reliable']:
                    diffs.append(a['diverse']['reliable'][representation]['accuracy']-a[other]['reliable'][representation]['accuracy'])
            delta=np.array(diffs)
            idx=rng.integers(len(delta),size=(10000,len(delta)))
            res[representation][other]=dict(median=float(np.median(delta)),positive=int((delta>0).sum()),measurable=len(delta),
                total_tracks=n,bootstrap_95=np.quantile(np.median(delta[idx],axis=1),[.025,.975]).tolist())
    return res

def score():
    r.checked(r.HERE/'protocol.md',r.PROTOCOL)
    folder=r.WORK/'forecasts'
    seal=json.loads((folder/'forecasts.json').read_bytes())
    if seal['protocol_sha256']!=r.PROTOCOL:
        raise ValueError('Wrong protocol')
    rows=seal['forecast_roster']
    if len(rows)!=30:
        raise ValueError('Incomplete forecast inventory')
    for key,row in rows.items():
        r.checked(folder/(key+'.npz'),row['sha256'])
    groups={}
    for label,table,directory,role,prefix,n in [
        ('fma16',r.read(r.ART/'stock/stock.json',r.FMA)['sources'],r.ART/'stock','test','fma-',16),
        ('fma7',r.read(r.ART/'recording-spectrum/sources.json',r.NEW)['sources'],r.ART/'recording-spectrum/stock','new_test','new-',7)]:
        group={}
        for row in table:
            if row['role']==role:
                track=f"{row['track_id']:06d}"
                with np.load(r.checked(directory/(track+'.npz'),row['track_sha256']),allow_pickle=False) as z:
                    truth=z['stock']
                group[track]=assess(material(folder,rows,prefix+track),truth)
        if len(group)!=n:
            raise ValueError('Different artist test roster')
        groups[label]=group
    groups['named8']={}
    mixed,fresh=read_stock()
    for key,cuts,stock in [('mixed-a',MIXED,mixed),('fresh-a',FRESH,fresh)]:
        forecast=material(folder,rows,key)
        for label,(lo,hi) in cuts.items():
            groups['named8'][label]=assess({k:v[lo:hi] for k,v in forecast.items()},stock[lo:hi])
    rf=material(folder,rows,'3205')
    prior=r.read(r.ART/'forecast/forecast.json',COARSE)['forecasts']['3205']
    with np.load(r.checked(r.ART/'forecast'/prior['file'],prior['sha256']),allow_pickle=False) as z:
        anchor=z['seven']
    perf=r.BASE/'music-period-trajectory/performance'
    clock=r.read(perf/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')['registration_clock']['cd_minus_radio_samples']
    cd,_=read_mono(perf/'track01.flac')
    radio={}
    for key,lo,src in [('primary',120,5.2),('second',720,17.2)]:
        s=slice(lo,lo+600)
        begin=2*clock+round(src*32000)
        cuts={k:v[s] for k,v in rf.items()}
        radio[key]=assess(cuts,cd[begin:begin+384000],anchor[s])
        if key=='primary':
            radio['historical']=assess(cuts,history())
    duet=material(folder,rows,'duet')
    archive=r.checked(r.BASE/'nov19-received-period/reference/170940-audio.wav','5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18')
    excerpt,rate=sf.read(archive,start=42*48000,stop=52*48000,always_2d=True)
    if rate!=48000:
        raise ValueError('Different duet archive clock')
    begin=2198*640-42*32000
    truth=32768*resample_poly(excerpt.mean(axis=1),2,3)[begin:begin+300*640]
    radio['duet']=assess(duet,truth,duet['deployed_audio'])
    summary={key:summarise(rows) for key,rows in groups.items()}
    def metric(key,arm,which,stat='accuracy'):
        return radio[key]['arms'][arm]['reliable'][which][stat]
    gates={}
    for representation in ('sequence','oscillator'):
        gates[representation+'_primary_95pct_retained']=metric('primary','diverse',representation,'hits') >= .95*metric('primary','deployed',representation,'hits')
        gates[representation+'_second_gain_5pct']=metric('second','diverse',representation)-metric('second','deployed',representation)>=.05
    gates['duet_sequence_no_loss']=metric('duet','diverse','sequence')>=metric('duet','deployed','sequence')
    gates['positive_sequence_median_each_cohort']=all(v['sequence']['deployed']['median']>0 for v in summary.values())
    gates['above_shifted_both_cds']=all(metric(k,'diverse','sequence')>metric(k,'shifted','sequence') for k in ('primary','second'))
    gates['nonnegative_signed_broadband_each_cohort']=all(v['broadband']['deployed']['median']>=0 for v in summary.values())
    gates['second_broadband_gain']=metric('second','diverse','broadband')>metric('second','deployed','broadband')
    gates['primary_lsd_limit']=radio['primary']['arms']['diverse']['full_db']-radio['primary']['arms']['deployed']['full_db']<=.10
    return dict(protocol_sha256=r.PROTOCOL,scorer_sha256=r.digest(Path(__file__)),forecasts_sha256=r.digest(folder/'forecasts.json'),
        signed_baselines_verified=True,summary=summary,radio=radio,groups=groups,gates=gates,passes=all(gates.values()))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    with threadpool_limits(1):
        r.write(p.parse_args().output,score())
