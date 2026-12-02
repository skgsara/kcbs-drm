"""Compare sealed signed-waveform and ordered pitch tracks against separated components."""
from collections import defaultdict
from pathlib import Path
import numpy as np
from pitches import OUT,HERE,CLIPS,PROTO,checked,read,sha,save

ROLES=('voice','bass')
ARMS=('signed','ordered','tcx')
TESTS=('match','early','late','octave_minus','octave_plus','folded')


def body(seal,key):
    item=seal['rows'][key]
    return np.load(checked(OUT/item['file'],item['sha256']),allow_pickle=False)


def trials(query,ref):
    tests={}
    for name in TESTS:
        shift = 100 if name=='early' else (-100 if name=='late' else 0)
        target=np.roll(ref,shift)
        dist=1200*np.log2(query/target)
        if name=='octave_minus': dist-=1200
        if name=='octave_plus': dist+=1200
        if name=='folded': dist=(dist+600)%1200-600
        tests[name]=np.c_[np.isfinite(dist),np.abs(dist)<=100]
    return tests


def count(q):
    n,hits=np.sum(q,axis=0,dtype=int)
    return {'joint_words':int(n),'hits':int(hits),'fraction':float(hits/n) if n else None}


def summarize(group):
    result={k:count(np.concatenate([g[k] for g in group])) for k in TESTS}
    common=[g['match'][:,0]&g['early'][:,0]&g['late'][:,0] for g in group]
    result['same_denominator_wrong_time']={k:count(np.concatenate([g[k][m] for g,m in zip(group,common)]))
                                            for k in ('match','early','late')}
    return result


def passes(summary,nsections,required_tracks,calibration):
    ok=summary['match']
    a=ok['fraction']
    if a is None or ok['joint_words']<75 or nsections<required_tracks: return False
    w=[summary[k]['fraction'] for k in ('early','late')]
    if any(v is None for v in w): return False
    if calibration: return a>=.70 and a-max(w)>=.15
    return a>=.30 and a-max(w)>=.10 and a>max(summary[k]['fraction'] for k in ('octave_minus','octave_plus'))


def two_roles(q,v,b):
    contrast=np.isfinite(q)&np.isfinite(v)&np.isfinite(b)&(np.abs(1200*np.log2(v/b))>200)
    return {key:count(trials(q[contrast],ref[contrast])['match']) for key,ref in [('voice',v),('bass',b)]}


def combine_contrasts(records):
    out={}
    for k in ROLES:
        n=sum(r[k]['joint_words'] for r in records)
        h=sum(r[k]['hits'] for r in records)
        out[k]={'joint_words':n,'hits':h,'fraction':h/n if n else None}
    return out


def controls():
    refs=read(OUT/'controls-target-seal.json'); probes=read(OUT/'probe-seal.json')
    key=read(OUT/'probe-key.json')
    if set(probes['rows'])!=set(key) or len(key)!=16: raise ValueError('Incomplete blind probes')
    items={}; allx=defaultdict(list); contrasts=defaultdict(list)
    source_names=read(OUT/'control-key.json')
    for probe,pair in key.items():
        song,positive=pair['song'],pair['role']
        q=body(probes,probe)
        with body(refs,song) as f:
            assert len(q)==len(f['voice'])==len(f['bass'])
            tr={k:trials(q,f[k]) for k in ROLES}
            co=two_roles(q,f['voice'],f['bass'])
        for k in ROLES: allx[(positive,k)].append(tr[k])
        contrasts[positive].append(co)
        items[probe]={'title':Path(source_names[song]['member']).name,'known_channel':positive,
              'separated':{k:summarize([tr[k]]) for k in ROLES},'distinct_roles':co}
    group={}
    for pos in ROLES:
        tr=allx[pos,pos]
        num=sum(g['match'][:,0].any() for g in tr)
        s=summarize(tr)
        group[pos]={'known_source_vs_separated':s,'eligible_tracks':int(num),
            'other_separated_channel':summarize(allx[pos,ROLES[1-ROLES.index(pos)]]),
            'joint_distinct_role':combine_contrasts(contrasts[pos]),
            'passed':bool(passes(s,num,3,True))}
    return {'tracks':items,'by_known_role':group}


def bootstrap(trials_by_section):
    rng=np.random.default_rng(2026120546)
    total=np.zeros((2000,3,2),int)
    for g in trials_by_section:
        blocks=np.asarray([[g[k][i:i+50].sum(axis=0) for k in ('match','early','late')]
                   for i in range(0,len(g['match']),50)],int)
        use=rng.integers(len(blocks),size=(len(total),len(blocks)))
        total+=blocks[use].sum(1)
    ratios=np.divide(total[:,:,1],total[:,:,0],out=np.full((2000,3),np.nan),where=total[:,:,0]>0)
    def bounds(x):
        x=x[np.isfinite(x)]
        return np.quantile(x,[.025,.975]).tolist() if len(x) else None
    return {'exact_fraction_95':bounds(ratios[:,0]),'exact_minus_stronger_displacement_95':
                        bounds(ratios[:,0]-np.maximum(ratios[:,1],ratios[:,2]))}


def performances(cal):
    ref=read(OUT/'performance-target-seal.json'); forecast=read(OUT/'query-seal.json')
    if len(ref['rows'])!=7 or set(forecast['rows'])!=set(ref['rows']): raise ValueError('Incomplete source coverage')
    sections={}; allx=defaultdict(list); allco=defaultdict(list)
    for key,kind,*_ in CLIPS:
        with body(forecast,key) as q,body(ref,key) as r:
            n=len(q['signed'])
            s={'native_first_word':forecast['rows'][key]['native_first'],'reference_start_seconds':forecast['rows'][key]['reference_start_seconds'],
               'timeline_words':n,'received':int(q['observed'].sum()),'valid_reference_words':{k:int(np.isfinite(r[k]).sum()) for k in ROLES},
               'valid_query_words':{k:int(np.isfinite(q[k]).sum()) for k in ARMS},'arms':{}}
            for arm in ARMS:
                tr={k:trials(q[arm],r[k]) for k in ROLES}
                co=two_roles(q[arm],r['voice'],r['bass'])
                s['arms'][arm]={**{k:summarize([tr[k]]) for k in ROLES},'distinct_roles':co}
                for k in ROLES: allx[kind,arm,k].append(tr[k])
                allco[kind,arm].append(co)
            sections[key]=s
    overall={}
    calibration_ok=all(v['passed'] for v in cal['by_known_role'].values())
    for kind in ('duet','instrumental'):
        summary={}
        for arm in ARMS:
            co=combine_contrasts(allco[kind,arm])
            rows={}
            for role in ROLES:
                alltr=allx[kind,arm,role]; qualified=sum(g['match'][:,0].any() for g in alltr)
                vals=summarize(alltr); n=co[role]['joint_words']
                c=passes(vals,qualified,3 if kind=='duet' else 2,False)
                other=ROLES[1-ROLES.index(role)]
                attributable=(calibration_ok and c and n>=25 and co[role]['fraction']-co[other]['fraction']>=.15)
                rows[role]={'results':vals,'eligible_sections':int(qualified),'passed_time_pitch':bool(c and cal['by_known_role'][role]['passed']),
                             'source_attributable':bool(attributable and (kind!='instrumental' or role!='voice'))}
                if kind=='duet': rows[role]['bootstrap']=bootstrap(alltr)
            summary[arm]={**rows,'distinct_roles':co}
        overall[kind]=summary
    return {'sections':sections,'performance_totals':overall}


def main():
    checked(HERE/'protocol.md',PROTO)
    seals={s:sha(OUT/(s+'-seal.json')) for s in ['query','probe','controls','controls-target','performance','performance-target']}
    cal=controls()
    results=performances(cal)
    report={'protocol_sha256':PROTO,'scorer_sha256':sha(__file__),'seals':seals,
        'model_sha256':read(OUT/'performance-seal.json')['model_sha256'],'control_archive_sha256':sha(OUT/'controls.zip'),
        'calibration':cal,**results}
    save(OUT/'results.json',report)
    save(HERE/'results.json',report)


if __name__=='__main__':
    main()
