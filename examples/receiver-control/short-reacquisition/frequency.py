"""Test the two other unmodified Dream channel-frequency interpolation kernels on short recordings."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import run

PROTOCOL='392d1e320ab65693cd19e115ff21da99eb9e68e605002535d707c886b2c3fdeb'


def job(args):
    trial,name=args
    old=run.WORK/trial/name
    dest=run.WORK/'frequency'/trial/name
    dest.mkdir(parents=True,exist_ok=False)
    original,previous=run.source(name)
    earlier=run.read(old/'result.json')
    source_rate,source_length=earlier['source_sample_rate'],earlier['source_samples']
    iq=old/'centered-48k.wav' if name in run.RAW else original
    if run.sha(iq)!=earlier['centered_iq_sha256'] or run.sha(original)!=run.PINS[name]:
        raise ValueError('source changed')
    if name in run.RAW:
        receipt=run.read(previous/'report.json')['diversity']
        paths=[run.confirmed(previous/q['directory']) for q in receipt['passes']+receipt['reacquisition_windows']
               if q.get('identity_accepted',True) and q['native_rows']]
    else:
        paths=[run.confirmed(previous),*(run.confirmed(old/r['directory']) for r in earlier['additional_full_baseline'])]
    paths.extend(run.confirmed(old/r['directory']) for r in earlier['windows'] if r['fac_accepted'] and r['native_rows'])
    cache={}
    baseline=run.checked_snapshot(old/'combined/transport',cache)
    cases=[]
    starts=[None,*[s for s in (1.25,3.5,6.,18.) if (s+12)*source_rate<=source_length]]
    for s in starts:
        for profile in ['linear-frequency','dft-frequency-linear-time']:
            tag='full' if s is None else f'start-{int(s*100):05d}'
            folder=dest/(tag+'-'+profile)
            receipt=run.row(iq,folder,profile,2,s,source_rate,source_length)
            if receipt['fac_accepted'] and receipt['native_rows']:
                paths.append(run.confirmed(folder))
            cases.append(receipt)
        if s is None:
            full,fc=run.snapshot(paths,dest/'full',cache)
            compared_full=run.compare(baseline,full)
    combined,cc=run.snapshot(paths,dest/'combined',cache)
    compared_new=run.compare(full,combined)
    all_changes=run.compare(run.checked_snapshot(old/'base/transport',cache),combined)
    covered=set(baseline.packets)
    for r in cases:
        path=str(dest/r['directory']/'rf/msc.bin')
        seen={k for k,origins in combined.witnesses.items() if path in origins}
        r['new_packets_in_fixed_schedule_order']=len(seen-covered)
        covered.update(seen)
    if covered!=set(combined.packets) or run.sha(original)!=run.PINS[name]:
        raise ValueError('unexpected packet witness or input change')
    run.save(dest/'result.json',dict(protocol_sha256=PROTOCOL,implementation_sha256=run.sha(Path(__file__)),source_sha256=run.PINS[name],
                                     preceding_trial_sha256=run.sha(old/'result.json'),profiles=cases,full=fc,combined=cc,
                                     gains_whole=compared_full,gains_additional_starts=compared_new,gains_all=all_changes))
    print(trial,name,'full',fc['packets'],fc['units'],fc['groups'],'combined',cc['packets'],cc['units'],cc['groups'],cc['complete_direct_words'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',choices=['first','repeat'])
    p.add_argument('source',nargs='+',choices=tuple(run.PINS))
    p.add_argument('--workers',type=int,choices=range(1,5),default=3)
    a=p.parse_args()
    if run.sha(run.HERE/'frequency-protocol.md')!=PROTOCOL:
        raise ValueError('new frequency-estimator protocol changed')
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(job,[(a.trial,n) for n in a.source]))
