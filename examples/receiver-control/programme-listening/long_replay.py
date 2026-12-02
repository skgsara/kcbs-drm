"""Verify complete long receptions and compare the listening tracks on shared native words."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from verify import HERE, check_wav, digest, load


def source(directory,expected):
    report=load(directory/'report.json')
    native=directory/report['receiver_report']
    if digest(native)!=report['receiver_report_sha256']:
        raise ValueError('Underlying receiver report changed')
    for key,value in [('iq_sha256',expected['source_sha256']),('consumed_sample_pairs',expected['raw_pairs']),
                      ('verified_audio_words',expected['verified_words'])]:
        if report[key]!=value:
            raise ValueError(f'Wrong {key} for {directory}')
    pin=expected['coverage']['combined']['projection_sha256']
    total=expected['coverage']['combined']['fully_observed_words']
    recordings={}
    summary={}
    for profile in ('music','speech'):
        result=report[profile]
        if result['projection_sha256']!=pin:
            raise ValueError('Different decoded native words')
        pieces=[]
        summaries=[]
        for f in result['files']:
            p=directory/f['file']
            summaries.append(check_wav(p,f))
            _,y=wavfile.read(p,mmap=True)
            y=y.reshape(-1,640)
            zero=f['first_native_tick']*20+f['first_slot']
            for offset,length in f['received_ranges']:
                pieces.append((np.arange(zero+offset,zero+offset+length),y[offset:offset+length]))
        coords=np.concatenate([c for c,_ in pieces])
        if len(coords)!=total or np.any(np.diff(coords)<=0):
            raise ValueError('Invalid full-reception timeline')
        recordings[profile]=(coords,np.concatenate([v for _,v in pieces]))
        summary[profile]=dict(wavs=summaries,ranges=len(pieces),estimated_seconds=len(coords)/50,
                              gap_seconds=sum(row['silence_samples'] for row in summaries)/32000)
    np.testing.assert_array_equal(recordings['music'][0],recordings['speech'][0])
    summary.update(iq_sha256=expected['source_sha256'],consumed_pairs=expected['raw_pairs'],projection_sha256=pin,words=total,
                   report_sha256=digest(directory/'report.json'),verified_evs_words=report['verified_audio_words'],services=report['services'])
    return summary,recordings


def band_power(wave):
    bins=np.fft.rfftfreq(640,1/32000)
    spectrum=abs(np.fft.rfft(wave*np.hanning(640),axis=1))**2
    return np.column_stack([10*np.log10(1+spectrum[:,(bins>=a)&(bins<b)].sum(1))
                            for a,b in [(50,350),(350,1000),(1000,4000),(4000,8000)]])


def comparison(a,b):
    a=a.astype(float); b=b.astype(float)
    fa,fb=band_power(a),band_power(b)
    return dict(words=len(a),identical_words=int(np.all(a==b,axis=1).sum()),
                identical_samples=int(np.count_nonzero(a==b)),signed_correlation=float(np.corrcoef(a.ravel(),b.ravel())[0,1]),
                rms_error=float(np.sqrt(np.mean((a-b)**2))),
                band_power_correlations=[float(np.corrcoef(x,y)[0,1]) for x,y in zip(fa.T,fb.T,strict=True)])


def run(root,out):
    prior=HERE.parent/'long-broadcast'
    sources=load(prior/'receptions.json')
    peer=load(prior/'peer.json')
    summaries={}
    summaries['29-minute'],unused=source(root/'nov27-long',sources['nov27'])
    del unused
    summaries['member'],member=source(root/'member',sources['nov28'])
    original=load(HERE/'replays.json')['receptions']['edogawa']
    expected=dict(source_sha256=original['iq_sha256'],raw_pairs=original['iq_pairs'],verified_words=0,
                  coverage=dict(combined=dict(projection_sha256=original['projection_sha256'],fully_observed_words=original['music']['received_words'])))
    summaries['edogawa'],edogawa=source(root/'expanded/edogawa',expected)
    m=member['music'][0]; e=edogawa['music'][0]
    c=np.intersect1d(m,e)
    if len(c)!=peer['shared_complete_direct_words']:
        raise ValueError('Earlier common native-word set changed')
    # A retained word needs the surrounding 50-word span in the shared reception on both sides.
    def interior(coords):
        mask=np.zeros(len(coords),bool)
        for ix in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1):
            if len(ix)>100:
                mask[ix[50:-50]]=True
        return coords[mask]
    shared=interior(c)
    shiftable=shared[np.isin(shared+250,interior(e))]
    results={}
    for kind in ('music','speech'):
        a,b=member[kind][1],edogawa[kind][1]
        sets=[('all',c,c),('interior',shared,shared),('shiftable',shiftable,shiftable),('peer_plus_5s',shiftable,shiftable+250)]
        results[kind]={name:comparison(a[np.searchsorted(m,left)],b[np.searchsorted(e,right)]) for name,left,right in sets}
        for case,old in [('all','all'),('interior','interior'),('shiftable','matched_on_shiftable_subset')]:
            if results[kind][case]['words']!=peer['estimates']['estimated_'+kind][old]['words']:
                raise ValueError('Previously registered peer comparison geometry changed')
    out.write_text(json.dumps(dict(protocol_sha256=digest(HERE/'long-protocol.md'),scorer_sha256=digest(Path(__file__)),
          prior_sha256=digest(prior/'receptions.json'),old_peer_sha256=digest(prior/'peer.json'),
          inputs=summaries,common=results),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('received',type=Path)
    p.add_argument('receipt',type=Path)
    a=p.parse_args()
    run(a.received,a.receipt)
