"""Verify the switched-trajectory forecasts and compare against fixed public recordings."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits
import hybrid as h
import sources
r=h.r

spec=spec_from_file_location('previous_artist_measure',h.HERE.parent/'evaluate.py')
m=module_from_spec(spec)
spec.loader.exec_module(m)
OLD='c54dc97a7d5b2259f79ef2fe04707e4907b46e5a7681fb85f0e370e0d8edc13b'
REMAP={'diverse':'matched','hybrid':'diverse','deployed':'deployed','shifted':'shifted'}

def assess(arr,truth,anchor=None):
    fields={'support':arr['support']}
    for new,old in REMAP.items():
        for part in ('sequence','audio','tone'):
            fields[old+'_'+part]=arr[new+'_'+part]
    result=m.assess(fields,truth,anchor)
    result['arms']={new:result['arms'][old] for new,old in REMAP.items()}
    return result

def verify(row,old):
    for arm in ('deployed','diverse'):
        if row['arms'][arm]!=old['arms'][arm]:
            raise ValueError('Previous waveform or period score failed reproduction')

def summary(rows):
    generator=np.random.default_rng(2026120327)
    out={}
    for actual in ('sequence','oscillator','broadband','full_db'):
        out[actual]={}
        for other in ('deployed','diverse','shifted'):
            diffs=[]
            for row in rows.values():
                a=row['arms']
                if actual=='full_db':
                    diffs.append(a[other]['full_db']-a['hybrid']['full_db'])
                elif row['reliable']:
                    diffs.append(a['hybrid']['reliable'][actual]['accuracy']-a[other]['reliable'][actual]['accuracy'])
            arr=np.asarray(diffs)
            indices=generator.integers(len(arr),size=(10000,len(arr)))
            out[actual][other]=dict(median=float(np.median(arr)),positive=int((arr>0).sum()),measurable=len(arr),
                total=len(rows),bootstrap_95=np.quantile(np.median(arr[indices],axis=1),[.025,.975]).tolist())
    return out

def run():
    r.checked(h.HERE/'protocol.md',sources.PIN)
    folder=sources.W/'forecasts'
    seal=json.loads((folder/'seal.json').read_bytes())
    if seal['protocol_sha256']!=sources.PIN or seal['new_encoded_sha256']!=r.digest(sources.W/'sources.json'):
        raise ValueError('Incorrect full forecast seal')
    rows=seal['sources']
    fresh=json.loads((sources.W/'sources.json').read_bytes())
    if len(rows)!=30+len(fresh['sources']):
        raise ValueError('Incomplete forecast inventory')
    for key,row in rows.items():
        r.checked(folder/(key+'.npz'),row['sha256'])
    original=r.read(r.WORK/'results.json',OLD)
    tables=[('fma16',r.read(r.ART/'stock/stock.json',r.FMA)['sources'],r.ART/'stock','test','fma-'),
            ('fma7',r.read(r.ART/'recording-spectrum/sources.json',r.NEW)['sources'],r.ART/'recording-spectrum/stock','new_test','new-'),
            ('uninspected',fresh['sources'],sources.W/'encoded','fresh_physical_switch','virgin-')]
    groups={}
    for label,tracks,directory,role,prefix in tables:
        results={}
        for row in tracks:
            if row['role']!=role:
                continue
            tid=f"{row['track_id']:06d}"
            native=m.material(folder,rows,prefix+tid)
            with np.load(r.checked(directory/(tid+'.npz'),row['track_sha256']),allow_pickle=False) as z:
                results[tid]=assess(native,z['stock'])
            if label!='uninspected':
                verify(results[tid],original['groups'][label][tid])
        groups[label]=results
    groups['named8']={}
    mixed,fresh=m.read_stock()
    for key,cuts,stock in [('mixed-a',m.MIXED,mixed),('fresh-a',m.FRESH,fresh)]:
        native=m.material(folder,rows,key)
        for label,(lo,hi) in cuts.items():
            row=assess({k:v[lo:hi] for k,v in native.items()},stock[lo:hi])
            verify(row,original['groups']['named8'][label])
            groups['named8'][label]=row
    prior=r.read(r.ART/'forecast/forecast.json',m.COARSE)['forecasts']['3205']
    with np.load(r.checked(r.ART/'forecast'/prior['file'],prior['sha256']),allow_pickle=False) as z:
        anchor=z['seven']
    native=m.material(folder,rows,'3205')
    perf=r.BASE/'music-period-trajectory/performance'
    clock=r.read(perf/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')['registration_clock']['cd_minus_radio_samples']
    cd,_=m.read_mono(perf/'track01.flac')
    radio={}
    for label,offset,seconds in [('primary',120,5.2),('second',720,17.2)]:
        sl=slice(offset,offset+600)
        begin=2*clock+round(seconds*32000)
        cut={k:v[sl] for k,v in native.items()}
        radio[label]=assess(cut,cd[begin:begin+384000],anchor[sl])
        if label=='primary':
            radio['historical']=assess(cut,m.history())
    d=m.material(folder,rows,'duet')
    archive=r.checked(r.BASE/'nov19-received-period/reference/170940-audio.wav','5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18')
    audio,rate=sf.read(archive,start=42*48000,stop=52*48000,always_2d=True)
    if rate!=48000:
        raise ValueError('Wrong duet sample rate')
    idx=2198*640-42*32000
    radio['duet']=assess(d,32768*resample_poly(audio.mean(1),2,3)[idx:idx+300*640],d['deployed_audio'])
    for label,row in radio.items():
        verify(row,original['radio'][label])
    cohort={g:summary(rows) for g,rows in groups.items()}
    fg=cohort['uninspected']
    def hits(label,arm,which):
        return radio[label]['arms'][arm]['reliable'][which]['hits']
    checks=dict(primary_sequence_retained=hits('primary','hybrid','sequence')>=hits('primary','deployed','sequence'),
                primary_oscillator_retained=hits('primary','hybrid','oscillator')>=hits('primary','deployed','oscillator'),
                both_followup_broadcasts_sequence_improve=all(hits(k,'hybrid','sequence')>hits(k,'deployed','sequence') for k in ('second','duet')),
                both_followup_broadcasts_signed_broadband_improve=all(hits(k,'hybrid','broadband')>hits(k,'deployed','broadband') for k in ('second','duet')),
                primary_lsd_limit=radio['primary']['arms']['hybrid']['full_db']-radio['primary']['arms']['deployed']['full_db']<=.10,
                fresh_artists_positive_sequence_median=fg['sequence']['deployed']['median']>0,
                fresh_artists_positive_broadband_median=fg['broadband']['deployed']['median']>0,
                fresh_artists_half_improve_broadband=fg['broadband']['deployed']['positive']*2>=fg['broadband']['deployed']['measurable'],
                both_cds_stronger_than_displaced=all(hits(k,'hybrid','sequence')>hits(k,'shifted','sequence') for k in ('primary','second')))
    audition={k:all(hits(k,'hybrid',t)>max(hits(k,'deployed',t),hits(k,'shifted',t)) for t in ('sequence','broadband'))
        for k in ('primary','second','duet')}
    return dict(protocol_sha256=sources.PIN,seal_sha256=r.digest(folder/'seal.json'),evaluator_sha256=r.digest(Path(__file__)),
        published_comparators_reproduced=True,measures=cohort,cases=groups,retrospective_radio=radio,
        checks=checks,passes=all(checks.values()),experimental_audition=audition)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_output',type=Path)
    with threadpool_limits(1):
        r.write(p.parse_args().new_output,run())
