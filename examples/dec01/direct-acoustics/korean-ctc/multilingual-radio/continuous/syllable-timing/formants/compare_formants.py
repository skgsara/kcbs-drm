"""Score frozen relative F1 and F2 on new annotated voices and a two-sideband reference."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import re
import tarfile
from zipfile import ZipFile

import numpy as np

from predict_formants import AXES, HELD, HERE, PIN, WORK, assigned, classified, d, extract, measures, save_npz
from coverage import sideband_check
from read_continuous import AM


def combine(rows):
    groups=list(rows)
    if not groups:return np.array([],bool),np.array([],bool)
    return tuple(np.concatenate(col) for col in zip(*groups))


def held_annotations(stems):
    sources={}
    with tarfile.open(d.raw.checked(d.CORPUS/'label.tgz',d.LABELS)) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as archive:
        for speaker,stem in stems.items():
            blob=archive.read(stem+'.TextGrid');tiers=re.split(r'item \[\d+\]:',blob.decode('utf-16'))
            tier,=[t for t in tiers if 'name = "phoneme"' in t]
            # One grid legitimately spells its zero origin as -0. Parse both signs.
            intervals=re.findall(r'intervals \[\d+\]:\s*xmin = (\S+)\s*xmax = (\S+)\s*text = "([^"]*)"',tier)
            if len(intervals)!=int(re.search(r'intervals: size = (\d+)',tier)[1]):
                raise ValueError('Incomplete held phone tier: '+stem)
            labels=[(float(a),float(b),v) for a,b,v in intervals if v in d.VOWELS and 0<=float(a)<float(b)<=240]
            sources[speaker]=(labels,sha256(blob).hexdigest())
    return sources


def donor_scores(data,truth,fit):
    result={}
    for axis,settings in fit.items():
        rng=np.random.default_rng(20261207);obs={};reports={}
        for name,src in data.items():
            target=assigned(src['time'],truth[name][0]);ref,pred,eligible=classified(src,target,axis,settings['order'],settings['threshold'])
            obs[name]=(ref,pred);reports[name]=dict(**measures(ref,pred),eligible_matched_vowels=eligible,
              absent_resonances=eligible-len(ref),annotated_phone_grid=truth[name][1])
        actual=measures(*combine(obs.values()));false=[]
        for _ in range(199):
            rows=[(ref,np.roll(pred,int(rng.integers(1,len(pred))))) for ref,pred in obs.values()]
            false.append(measures(*combine(rows))['balanced'])
        med=float(np.median([v['balanced'] for v in reports.values()]));m=max(false)
        result[axis]=dict(voices=reports,pooled=actual,median_speaker_balanced_accuracy=med,maximum_rotated=m,
           draws_at_least_observed=sum(f>=actual['balanced'] for f in false),
           passed=bool(actual['high']+actual['low']>=200 and min(actual['high'],actual['low'])>=50 and
                       med>=.70 and actual['balanced']>m))
    return result


def take_pairs(first,second,tol):
    times=d.pairs(first,second,tol)
    return np.searchsorted(first,times[:,0]),np.searchsorted(second,times[:,1])


def one_panel(a,b,radio,side,axis,settings):
    rank='rank'+str(settings['order']);column=AXES[axis][2];threshold=settings['threshold']
    u,l=(side[k] for k in ('upper','lower'))
    ui,li=(np.flatnonzero((src['time']>=a)&(src['time']<b)) for src in (u,l))
    pu,pl=take_pairs(u['time'][ui],l['time'][li],.040);ui,li=ui[pu],li[pl]
    ux,lx=u[rank][ui,column],l[rank][li,column];measured=np.isfinite(ux)&np.isfinite(lx)
    su,sl=ux>=threshold,lx>=threshold
    kept=measured&(su==sl)&(abs(ux-threshold)>=.05)&(abs(lx-threshold)>=.05)
    ref=su[kept];times=(u['time'][ui[kept]]+l['time'][li[kept]])/2
    report=dict(sideband_coincident=len(ui),sideband_measured=int(measured.sum()),
             sideband_agreement=measures(su[measured],sl[measured]),consensus_high=int(ref.sum()),consensus_low=int((~ref).sum()),arms={})
    samples={}
    for arm,src in radio.items():
        hi=np.flatnonzero((src['time']>=a)&(src['time']<b));ix,iy=take_pairs(times,src['time'][hi],.060);iy=hi[iy]
        values=src[rank][iy,column];good=np.isfinite(values);pred=values[good]>=threshold;target=ref[ix[good]]
        counts=measures(target,pred);samples[arm]=(target,pred,times[ix[good]]-a)
        report['arms'][arm]=dict(**counts,time_matched=len(ix),classified=len(pred),total_reference=len(ref),
                  coverage=len(pred)/max(1,len(ref)),recall_including_missing=(counts['high_hits']+counts['low_hits'])/max(1,len(ref)))
    return report,samples,(su[measured],sl[measured])


def broadcast(radio,side,fit,held):
    result={}
    for axis,settings in fit.items():
        rng=np.random.default_rng(20261207);panels={};sets={};agreements=[]
        for a,b in d.WINDOWS:
            p,obs,cross=one_panel(a,b,radio,side,axis,settings);panels[str(a)]=p;sets[a]=obs;agreements.append(cross)
        summary={}
        for arm in radio:
            true=measures(*combine(row[arm][:2] for row in sets.values()))
            total=sum(p['arms'][arm]['total_reference'] for p in panels.values());valid=true['high']+true['low']
            summary[arm]=dict(**true,total_reference=total,coverage=valid/max(1,total),
                              recall_including_missing=(true['low_hits']+true['high_hits'])/max(1,total))
        selected=summary['received'];null={'whole':[],'local':[]}
        for _ in range(199):
            global_rows=[];local_rows=[]
            for a,b in d.WINDOWS:
                ref,hyp,t=sets[a]['received'];sample=hyp.copy();groups=(t//2).astype(int)
                for block in np.unique(groups):
                    idx=np.flatnonzero(groups==block);sample[idx]=rng.permutation(hyp[idx])
                local_rows.append((ref,sample))
                shift=int(rng.integers(1,len(hyp))) if len(hyp)>1 else 0
                global_rows.append((ref,np.roll(hyp,shift)))
            for k,rows in [('whole',global_rows),('local',local_rows)]:null[k].append(measures(*combine(rows))['balanced'])
        scores={k:dict(maximum=max(v),q95=float(np.quantile(v,.95)),draws_at_least_matched=sum(s>=selected['balanced'] for s in v),
                       values=v) for k,v in null.items()}
        cmp=measures(*combine(agreements)); metric=selected['balanced']
        passed=bool(held[axis]['passed'] and cmp['balanced']>=.75 and selected['low']+selected['high']>=60 and
             min(selected['low'],selected['high'])>=15 and metric>=.60 and all(metric>v['maximum'] for v in scores.values()))
        sensitivity={}
        for a,b in ((57,76),(95,114)):
            p,_,_=one_panel(a,b,radio,side,axis,settings);sensitivity[str(a)]=p
        result[axis]=dict(panels=panels,pooled=summary,sideband_agreement=cmp,controls=scores,
             both_original_19s=sensitivity,passed=passed,treatment_gain=passed and all(metric>=summary[k]['balanced']+.02 for k in ('untreated','rotated')))
    return result


def run():
    d.raw.checked(HERE/'protocol.md',PIN);seal=d.strong.read(WORK/'seal.json')
    if seal['protocol']!=PIN or seal['code']!=d.raw.digest(HERE/'predict_formants.py'):raise ValueError('Wrong predictor')
    fit=d.strong.read(d.raw.checked(WORK/'fit.json',seal['fit']))['selected'];orders=sorted({s['order'] for s in fit.values()})
    data={}
    with np.load(d.raw.checked(WORK/'forecasts.npz',seal['forecasts']),allow_pickle=False) as z:
        for k in z.files:
            who,feature=k.split('_');data.setdefault(who,{})[feature]=z[k]
    held=donor_scores({k:data[k] for k in HELD},held_annotations(seal['recordings']),fit)
    weighted=np.load(d.raw.checked(AM,d.raw.AM),allow_pickle=False);up,down,error=sideband_check(weighted)
    side={name:extract(wave,12000,orders) for name,wave in [('upper',up),('lower',down)]}
    for v in side.values():v['time']+=5.28546875
    save_npz(WORK/'sidebands.npz',side)
    air=broadcast({k:data[k] for k in ('received','rotated','untreated')},side,fit,held)
    d.strong.save(WORK/'result.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),seal=d.raw.digest(WORK/'seal.json'),
                    sidebands=d.raw.digest(WORK/'sidebands.npz'),sideband_reconstruction_error=error,settings=fit,held=held,radio=air))


if __name__=='__main__':run()
