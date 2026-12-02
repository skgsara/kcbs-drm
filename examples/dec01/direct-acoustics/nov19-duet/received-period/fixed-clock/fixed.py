"""Render two isolated projected intervals and test their previously fixed performance origins."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from study import ROOT, WORK, PROTO, ALBUM, MUSIC, acoustic, checked, digest, read, save
from search import Match, arrays, best, range_query
from receive import mask_for_frames
from scipy.io import wavfile

REGISTER='8d49932c87a749eccf42dc96550a45bba25fa755cc4390132a9ef078d9bfb121'
OUT=WORK/'fixed-clock'
INTERVALS={'170940':(2597253360,300,2198),'173139':(2597319779,420,10878)}


def native_projection(name,start,n,path):
    parent=WORK/name/'diversity/transport/direct-slots.npz'
    pin=read(WORK/'queries.json')['sources'][name]['projection_sha256']
    with np.load(checked(parent,pin)) as z:
        ticks=z['ticks']
        chosen=(20*ticks+19>=start)&(20*ticks<start+n)
        t=ticks[chosen]
        b=z['direct_octets'][chosen]
        m=z['direct_octet_mask'][chosen]
    coords=t[:,None]*20+np.arange(20)
    inside=(coords>=start)&(coords<start+n)
    m=m&inside[:,:,None]
    b=np.where(m,b,0)
    with path.open('xb') as f:
        np.savez_compressed(f,ticks=t,direct_octets=b,direct_octet_mask=m)
    rows,slots=np.nonzero(m[:,:,np.arange(33)%3!=1].all(axis=2))
    return t[rows].astype('i8')*20+slots


def playback(out,start,n,observed):
    report=read(out/'report.json')
    pcm=np.zeros((n,640),'<i2')
    present=np.zeros(n,dtype=bool)
    for item in report['files']:
        i=item['first_native_tick']*20+item['first_slot']-start
        rate,a=wavfile.read(checked(out/item['file'],item['sha256']))
        assert rate==32000 and a.dtype==np.int16 and i>=0 and i+len(a)//640<=n
        pcm[i:i+len(a)//640]=a.reshape(-1,640)
        for j,length in item['received_ranges']:
            present[i+j:i+j+length]=True
    np.testing.assert_array_equal(present,observed)
    assert not pcm[~present].any()
    return pcm.ravel(),report


def render():
    OUT.mkdir(exist_ok=False)
    incoming=read(WORK/'queries.json')['sources']
    rows={}
    for name,(start,n,ref_start) in INTERVALS.items():
        out=OUT/name;out.mkdir()
        path=out/'observed.npz'
        native=native_projection(name,start,n,path)
        observed=np.zeros(n,dtype=bool)
        observed[native-start]=True
        model_dirs=[out/'estimated-music',out/'estimated-repeat-rate']
        for prog,dst,extra in [('estimate_kcbs_music.py',model_dirs[0],['--refine-music']),
                               ('estimate_kcbs_repeat_rate.py',model_dirs[1],[])]:
            subprocess.run([sys.executable,'-B',ROOT/'scripts'/prog,path,dst,*extra],check=True,
                           stdout=subprocess.DEVNULL)
        broad,info=playback(model_dirs[0],start,n,observed)
        tone,per=playback(model_dirs[1],start,n,observed)
        assert info['projection_sha256']==per['projection_sha256']==digest(path)
        with np.load(checked(model_dirs[1]/per['track_file'],per['track_sha256'])) as z:
            np.testing.assert_array_equal(z['native_word'],native)
            hz=np.zeros(n)
            hz[observed]=z['repeat_hz']
            support=np.zeros(n,dtype=bool)
            support[observed]=z['tcx_support']
        valid=mask_for_frames(observed)
        native_tone=resample_poly(tone.astype(float)/32768,2,5)
        ahz,amask=acoustic.catalogue_periods(native_tone)
        features=acoustic.rhythm(resample_poly(broad.astype(float)/32768,2,5))
        q=out/'query.npz'
        with q.open('xb') as f:
            np.savez_compressed(f,hz=hz,mask=support,valid=valid,observed=observed,rhythm=features,
                                audible_hz=ahz,audible_reliable=amask&valid)
        exports={}
        for k,w in [('broadband',broad),('repeat-rate',tone)]:
            p=out/(k+'.wav')
            wavfile.write(p,32000,w)
            folder='estimated-music' if k=='broadband' else 'estimated-repeat-rate'
            prev=read(WORK/name/folder/'report.json')['files']
            row=next(r for r in prev if r['first_native_tick']*20+r['first_slot']<=start<r['first_native_tick']*20+r['first_slot']+r['timeline_slots'])
            _,old=wavfile.read(checked(WORK/name/folder/row['file'],row['sha256']),mmap=True)
            i=(start-row['first_native_tick']*20-row['first_slot'])*640
            exports[k]=dict(file=str(p.relative_to(OUT)),sha256=digest(p),
                            identical_full_run_samples=int(np.sum(w==old[i:i+n*640])),total=n*640)
        rows[name]=dict(start_word=start,closed_extent=n,reference_start_word=ref_start,received=int(observed.sum()),
                        rhythm=int(valid.sum()),pitch=int(support.sum()),metric='combined' if support.sum()>=30 else 'rhythm',
                        projection_sha256=digest(path),query_sha256=digest(q),waves=exports,
                        original_iq_sha256=incoming[name]['source_iq_sha256'])
    save(OUT/'queries.json',dict(protocol_sha256=REGISTER,code_sha256=digest(Path(__file__)),sources=rows))


def orders(n,seed):
    rng=np.random.default_rng(seed);base=np.arange(n//20);out=[]
    while len(out)<99:
        perm=rng.permutation(base)
        if not np.array_equal(perm,base):out.append(perm)
    return out


def positives(q,metric):
    sources=read(checked(ALBUM/'queries.json',digest(MUSIC/'album-acoustics/queries.json')))['queries']
    tracks=read(checked(ALBUM/'features.json',digest(MUSIC/'album-acoustics/features.json')))['tracks']
    refs={str(r['track']):arrays(ALBUM/'features',r) for r in tracks if r['track'] in (1,7)}
    rows={}
    for k,expected in [('primary',127.253),('disjoint',140.253)]:
        sample=range_query(arrays(ALBUM,sources['3205-'+k]),0,len(q['valid']))
        known=dict(rhythm=sample['rhythm'],valid=q['valid'],hz=sample['hz'],mask=sample['mask']&q['observed'])
        winner=best({n:Match(known,v).scores() for n,v in refs.items()},metric)
        rows[k]=dict(winner=winner,support=int(known['mask'].sum()),expected_seconds=expected,
                     passed=winner['track']=='1' and abs(winner['start_seconds']-expected)<=.30
                     and (metric=='rhythm' or known['mask'].sum()>=30))
        rows[k]['passed']=bool(rows[k]['passed'])
    return rows


def wave_measure(q,record,origin):
    t=np.arange(len(q['valid']))+origin
    g=q['mask']&q['audible_reliable']
    for d in (-250,0,250):g&=record['mask'][t+d]
    out={}
    for d in (-250,0,250):
        r=q['valid']
        p=np.abs(1200*np.log2(q['audible_hz'][g]/record['hz'][t[g]+d]))
        corr=[]
        for col in range(4):
            x=q['rhythm'][r,col]; y=record['rhythm'][t[r]+d,col]
            v=np.corrcoef(x,y)[0,1]
            corr.append(float(v) if np.isfinite(v) else 0.)
        out[str(d)]=dict(eligible=int(g.sum()),within_semitone=int((p<=100).sum()),
                    within_semitone_fraction=float(np.mean(p<=100)) if len(p) else None,
                    eligible_rhythm=int(r.sum()),rhythm_by_band_and_attack=corr,rhythm=float(np.mean(corr)))
    return out


def score():
    qs=read(OUT/'queries.json')
    assert qs['protocol_sha256']==REGISTER and qs['code_sha256']==digest(Path(__file__))
    references=read(WORK/'references.json')['sources']
    targets={n:arrays(WORK/'reference',references[n]) for n in INTERVALS}
    results={}
    for i,(name,rec) in enumerate(qs['sources'].items()):
        n,origin,metric=rec['closed_extent'],rec['reference_start_word'],rec['metric']
        with np.load(checked(OUT/name/'query.npz',rec['query_sha256'])) as z:
            q={k:z[k] for k in z.files}
        control=positives(q,metric)
        scores={k:Match(q,r).scores() for k,r in targets.items()}
        fixed=float(scores[name][metric][origin])
        ranks={}
        for k,m in scores.items():
            a=m[metric]
            ranks[k]=dict(candidate_percentile=float(np.mean(a<fixed)),origins=len(a),at_least_fixed=int(np.sum(a>=fixed)),
                          quantile_99=float(np.quantile(a,.99)),highest=float(a.max()),argmax=int(np.argmax(a)))
        o=orders(n,2026120361+i)
        sample=range_query(targets[name],origin,origin+n)
        null=Match(q,sample).permutations(o,metric)
        row=dict(controls=control,fixed_score=fixed,ranks=ranks,search=best(scores,metric),fixed_null=null.tolist(),
                 fixed_metric=metric,fixed_origin_word=origin,
                 shifted={str(d):float(scores[name][metric][origin+d]) for d in (-250,250)},
                 audible=wave_measure(q,targets[name],origin))
        if name=='173139':
            short=arrays(WORK/'reference',references['old-short'])
            assert len(short['mask'])==n
            honest=float(Match(q,short).scores()[metric][0])
            shifted={str(d):float(Match(q,{k:np.roll(v,d,axis=0) for k,v in short.items()}).scores()[metric][0]) for d in (-100,100)}
            ns=Match(q,short).permutations(o,metric)
            row['historical']=dict(fixed_score=honest,shifted=shifted,perm_99th=float(np.quantile(ns,.99)),
                                   permutation_p=(1+int(np.sum(ns>=honest)))/100,
                                   passed=bool(honest>max(*shifted.values(),np.quantile(ns,.99))))
        results[name]=row
    joint=np.max([r['fixed_null'] for r in results.values()],axis=0)
    for name,r in results.items():
        value=r['fixed_score']
        r['global_p']=(1+int(np.sum(joint>=value)))/100
        r['fixed_pass']=bool(all(c['passed'] for c in r['controls'].values()) and qs['sources'][name]['rhythm']>=150
                            and value>max(r['shifted'].values()) and
                            all(value>t['quantile_99'] for t in r['ranks'].values()) and r['global_p']<=.025
                            and r.get('historical',{'passed':True})['passed'])
        r['standalone_title']=r['fixed_pass'] and r['search']['track']==name
        a=r['audible']
        r['timed_rhythm']=r['fixed_pass'] and all(a['0']['rhythm']>a[d]['rhythm'] for d in ('-250','250'))
        r['timed_repeat']=bool(r['fixed_pass'] and a['0']['eligible'] and
                              all(a['0']['within_semitone']>a[d]['within_semitone'] for d in ('-250','250')))
    save(OUT/'result.json',dict(protocol_sha256=REGISTER,original_protocol_sha256=PROTO,
                               queries_sha256=digest(OUT/'queries.json'),references_sha256=digest(WORK/'references.json'),
                               code_sha256=digest(Path(__file__)),results=results,joint_fixed_null_maxima=joint.tolist()))


if __name__=='__main__':
    checked(HERE/'protocol.md',REGISTER)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=('render','score'))
    {'render':render,'score':score}[p.parse_args().stage]()
