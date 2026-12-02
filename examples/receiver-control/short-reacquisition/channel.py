"""Test a specified 12 kHz front-end filter against nominal raw-IQ processing."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse

import numpy as np
import soundfile as sf
from scipy.signal import welch

import anchors
import run
from extract_iq_channel import extract

PROTOCOL='33f63926658793509802e0da8bde0ec5280fd5d082c573d453b5a7cf7d0479cc'


def evidence(path):
    x,rate=sf.read(path)
    x=x[:,0]+1j*x[:,1]
    f,p=welch(x,rate,nperseg=4096,nfft=4096,return_onesided=False)
    inner=abs(f)<4700
    outer=(abs(f)>6000)&(abs(f)<23500)
    if not outer.any():
        return dict(outside_6khz_acquired=False,rate=rate)
    top=np.flatnonzero(outer)[np.argmax(p[outer])]
    return dict(outside_6khz_acquired=True,rate=rate,outside_peak_hz=float(f[top]),
                peak_db_above_inner_median=float(10*np.log10(p[top]/np.median(p[inner]))),
                outer_to_inner_power_db=float(10*np.log10(p[outer].sum()/p[inner].sum())))


def job(args):
    trial,name=args
    original,_=run.source(name)
    standard,freq,stages=anchors.paths(trial,name)
    earlier=run.read(standard/'result.json')
    rate=earlier['source_sample_rate']
    length=earlier['source_samples']
    if run.sha(original)!=run.PINS[name]:
        raise ValueError('changed recording')
    pre=standard/'centered-48k.wav' if name in run.RAW else original
    if run.sha(pre)!=earlier['centered_iq_sha256']:
        raise ValueError('changed established front end')
    dest=run.WORK/'channel'/trial/name
    dest.mkdir(parents=True,exist_ok=False)
    src=dest/'channel-12k.wav'
    meta=extract(pre,src,0)
    if abs(meta['output_duration_seconds']-length/rate)>1/12000 or meta['output_sample_rate_hz']!=12000:
        raise ValueError('band selection lost the native timeline')
    paths=stages[0]+stages[1]
    cache={}
    before=run.checked_snapshot(freq/'combined/transport',cache)
    new=[]
    for start in [None,*run.schedule(length,rate)]:
        profiles=[('wiener',1),('linear-time',2)]
        if start is None:
            profiles.append(('linear-time-modmetric',2))
        for profile,iters in profiles:
            code='full' if start is None else f'start-{int(start*100):05d}'
            d=dest/(code+'-'+profile)
            r=run.row(src,d,profile,iters,start,rate,length)
            new.append(r)
            if r['fac_accepted'] and r['native_rows']:
                paths.append(run.confirmed(d))
        if start is None:
            full,full_counts=run.snapshot(paths,dest/'full',cache)
            delta_full=run.compare(before,full)
    final,counts=run.snapshot(paths,dest/'combined',cache)
    gained=run.compare(full,final)
    all_delta=run.compare(run.checked_snapshot(standard/'base/transport',cache),final)
    established=set(before.packets)
    for r in new:
        path=str(dest/r['directory']/'rf/msc.bin')
        owned={k for k,w in final.witnesses.items() if path in w}
        r['new_packets_in_fixed_schedule_order']=len(owned-established)
        established.update(owned)
    if established!=set(final.packets) or run.sha(original)!=run.PINS[name]:
        raise ValueError('source or witnessed coordinates changed')
    run.save(dest/'result.json',dict(protocol_sha256=PROTOCOL,implementation_sha256=run.sha(Path(__file__)),source_sha256=run.PINS[name],
                                     channel_sha256=run.sha(src),centered_input_sha256=run.sha(pre),channel_frontend=meta,source_spectrum=evidence(pre),
                                     original_iq_samples=length,original_iq_rate=rate,profiles=new,full=full_counts,combined=counts,
                                     gains_whole=delta_full,gains_additional_starts=gained,gains_all=all_delta))
    print(trial,name,'channel full',full_counts['packets'],full_counts['units'],full_counts['groups'],
          'combined',counts['packets'],counts['units'],counts['groups'],counts['complete_direct_words'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',choices=['first','repeat'])
    p.add_argument('source',nargs='+',choices=tuple(run.PINS))
    p.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    a=p.parse_args()
    if run.sha(run.HERE/'channel-protocol.md')!=PROTOCOL:
        raise ValueError('channel protocol changed')
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(job,[(a.trial,n) for n in a.source]))
