"""Validate held syllables, then measure donor-calibrated timing on independent sidebands."""
from pathlib import Path

import numpy as np

from detect import HELD, HERE, PIN, PROVENANCE, TOL, WINDOWS, WORK, annotations, envelope, events, masked, pairs, raw, strong
from coverage import sideband_check
from read_continuous import AM


def take(times,a,b):
    return times[(times>=a)&(times<b)]-a


def measured(ref,hyp,tol):
    matched=pairs(ref,hyp,tol)
    return dict(reference=len(ref),hypotheses=len(hyp),matches=len(matched),
                precision=len(matched)/max(1,len(hyp)),recall=len(matched)/max(1,len(ref)),
                f1=2*len(matched)/max(1,len(ref)+len(hyp)),
                median_absolute_error_ms=float(np.median(abs(matched[:,0]-matched[:,1]))*1000) if len(matched) else None)


def aggregate(rows):
    n,h,m=(sum(row[k] for row in rows) for k in ('reference','hypotheses','matches'))
    return dict(reference=n,hypotheses=h,matches=m,precision=m/max(1,h),recall=m/max(1,n),f1=2*m/max(1,n+h))


def local_rotate(times,duration,offsets):
    ix=np.minimum((times//2).astype(int),len(offsets)-1)
    start=2*ix
    width=np.minimum(2,duration-start)
    return np.sort(start+np.mod(times-start+offsets[ix],width))


def local_shifts(rng,duration):
    return rng.uniform(.3,1.7,(199,int(np.ceil(duration/2))))


def donor_scores(points,labels):
    src={};rng=np.random.default_rng(20261205)
    null=np.zeros((199,2,3), dtype=np.int64)
    regions=seconds=0
    for s in HELD:
        g=labels[s]; zone=g['regions'];seconds+=np.sum(zone[:,1]-zone[:,0]);regions+=g['accepted_words']
        offsets=local_shifts(rng,240)
        source=dict(eligible_words=g['eligible_words'],accepted_words=g['accepted_words'],
                eligible_seconds=float(np.sum(zone[:,1]-zone[:,0])),reference_syllables=len(g['nucleus']))
        for ki,(key,tol) in enumerate(TOL.items()):
            h=points[s+'_'+key];ref=g[key]
            true=measured(ref,masked(h,zone),tol)
            cadence=(np.arange(len(h))+.5)*240/len(h)
            fixed=measured(ref,masked(cadence,zone),tol)
            for idx,row in enumerate(offsets):
                shifted=masked(local_rotate(h,240,row),zone)
                null[idx,ki]+=np.array([len(ref),len(shifted),len(pairs(ref,shifted,tol))])
            source[key]=dict(matched=true,cadence=fixed)
        src[s]=source
    pooled={}
    for ki,key in enumerate(TOL):
        true=aggregate([s[key]['matched'] for s in src.values()])
        med=float(np.median([s[key]['matched']['f1'] for s in src.values()]))
        false=2*null[:,ki,2]/np.maximum(1,null[:,ki,0]+null[:,ki,1]);max_wrong=float(np.max(false))
        pooled[key]=dict(matched=true,median_speaker_f1=med,maximum_199_local=max_wrong,
                   draws_at_least_matched=int(np.sum(false>=true['f1'])),
                   fixed_cadence=aggregate([s[key]['cadence'] for s in src.values()]),
                   passed=bool(med>=.55 and true['f1']>max_wrong and true['reference']>=2000 and seconds>=200))
    return dict(speakers=src,pooled=pooled,valid_word_regions=regions,valid_speech_seconds=float(seconds))


def sidebands(settings):
    ref=np.load(raw.checked(AM,raw.AM),allow_pickle=False)
    upper,lower,error=sideband_check(ref)
    out={}
    for name,signal in [('upper',upper),('lower',lower)]:
        # AM-minus-DRM is negative. Convert each independently measured AM time back to DRM seconds.
        out[name]={k:v+5.28546875 for k,v in events(envelope(signal,12000),settings).items()}
    np.savez_compressed(WORK/'sideband-events.npz',**{f'{s}_{k}':v for s,d in out.items() for k,v in d.items()})
    return out,error


def broadcast(points,side,donors):
    rng=np.random.default_rng(20261206)
    clocks={a:(rng.uniform(2,b-a-2,199),local_shifts(rng,b-a)) for a,b in WINDOWS}
    result={}
    for kind,tol in TOL.items():
        null={key:[[] for _ in range(199)] for key in ('whole','local')};panels={}
        for a,b in WINDOWS:
            n=b-a
            up,lo=(take(side[s][kind],a,b) for s in ('upper','lower'))
            agreement=measured(up,lo,.040)
            paired=pairs(up,lo,.040)
            consensus=np.mean(paired,axis=1)
            estimates={}
            for arm in ('untreated','received','rotated'):
                h=take(points[arm+'_'+kind],a,b)
                estimates[arm]=dict(upper=measured(up,h,tol),lower=measured(lo,h,tol),consensus=measured(consensus,h,tol))
                # All three arms use the same physical displacement schedule.
                controls={}
                for key,offsets in zip(('whole','local'),clocks[a]):
                    f=[]
                    for idx,shift in enumerate(offsets):
                        displaced=np.sort(np.mod(h+shift,n)) if key=='whole' else local_rotate(h,n,shift)
                        val=measured(consensus,displaced,tol)
                        f.append(val['f1'])
                        if arm=='received':null[key][idx].append(val)
                    controls[key]=dict(max_f1=float(max(f)),q95_f1=float(np.quantile(f,.95)),
                               draws_at_least_matched=int(np.sum(np.array(f)>=estimates[arm]['consensus']['f1'])))
                estimates[arm]['controls']=controls
            panels[str(a)]=dict(seconds=n,sideband_agreement=agreement,arms=estimates)
        pool={arm:{ref:aggregate([s['arms'][arm][ref] for s in panels.values()]) for ref in ('upper','lower','consensus')}
              for arm in ('untreated','received','rotated')}
        side_score=aggregate([s['sideband_agreement'] for s in panels.values()]);true=pool['received']['consensus']['f1']
        controls={}
        for key,draws in null.items():
            f=np.array([aggregate(vals)['f1'] for vals in draws]);controls[key]=dict(maximum=float(np.max(f)),
                       q95=float(np.quantile(f,.95)),draws_at_least_matched=int(np.sum(f>=true)),f1=f.tolist())
        panels_above=sum(p['arms']['received']['consensus']['f1']>p['arms']['received']['controls']['local']['q95_f1'] for p in panels.values())
        improving=all(true>=pool[other]['consensus']['f1']+.02 for other in ('untreated','rotated'))
        timing=bool(donors['pooled'][kind]['passed'] and side_score['f1']>=.65 and panels_above>=2 and
                    all(true>control['maximum'] for control in controls.values()))
        result[kind]=dict(panels=panels,pooled=pool,sideband_agreement=side_score,clocks=controls,
                          panels_beating_local_q95=panels_above,registered_timing=timing,
                          improvement_over_both_comparators=improving,treatment_improves_timing=timing and improving)
    return result


def run():
    raw.checked(HERE/'protocol.md',PIN)
    header=strong.read(WORK/'receiver-seal.json')
    if header['protocol']!=PIN or header['code']!=raw.digest(HERE/'detect.py'):
        raise ValueError('Changed sonority predictor')
    settings=strong.read(raw.checked(WORK/'development.json',header['selection']))['selected']
    with np.load(raw.checked(WORK/'events.npz',header['events']),allow_pickle=False) as archive:
        points={k:archive[k] for k in archive.files}
    labels=annotations(HELD,strong.read(PROVENANCE)['provenance'])
    donors=donor_scores(points,labels)
    side,error=sidebands(settings)
    result=broadcast(points,side,donors)
    strong.save(WORK/'results.json',dict(protocol=PIN,predictor=header['code'],verifier=raw.digest(Path(__file__)),
        receiver_seal=raw.digest(WORK/'receiver-seal.json'),sideband_events=raw.digest(WORK/'sideband-events.npz'),
        source_labels=raw.digest(PROVENANCE),am_reference=raw.AM,am_reconstruction_maximum_error=error,
        selected_parameters=settings,held=donors,radio=result))


if __name__=='__main__':run()
