"""Rank whole performances by the shared clock of independently retrieved RF windows."""
import argparse
from itertools import permutations
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from search import Match, arrays, range_query
from study import ALBUM, RECORDS, WORK, checked, digest, read, save

PIN = 'c619d5ea01b9ae6d0a5590c0b42818741a2bbdc425aaaccbebd66b09884cf15e'
PREVIOUS = '30fbb1cd6e71289f62643b89e8cfb75d9542447be830ae3dab2cda5348297c72'
ALBUM_PIN = '69acc845ae20ee682b99d4efc0737cde357a346bd42d7d47515cb2709cec3504'
SEED = 2026120411
SPAN, EXCLUDE = 15, 200
TRACKS = list(RECORDS) + [f'W{i:02d}' for i in range(1,19)]


def clusters(offsets,elapsed):
    if not len(offsets):
        return dict(maximum=0,clocks=[])
    origins=np.unique(offsets)
    local=(offsets[None,:]>=origins[:,None]) & (offsets[None,:]<=origins[:,None]+SPAN)
    counts=local.sum(axis=1)
    maximum=int(counts.max())
    result=[]
    for start,keep in zip(origins[counts==maximum],local[counts==maximum]):
        result.append(dict(low=int(start),high=int(offsets[keep].max()),query_starts=elapsed[keep].tolist()))
    return dict(maximum=maximum,clocks=result)


def full_scores():
    previous=read(checked(WORK/'result.json',PREVIOUS))
    if digest(HERE.parent/'search.py')!=previous['search_sha256']:
        raise ValueError('The acoustic search changed')
    controls=read(checked(WORK/'controls.json',previous['controls_sha256']))
    query_manifest=read(checked(WORK/'queries.json',previous['queries_sha256']))
    references=read(checked(WORK/'references.json',previous['reference_sha256']))
    album=read(checked(ALBUM/'features.json',ALBUM_PIN))
    if controls['album_features_sha256']!=ALBUM_PIN:
        raise ValueError('Previous qualification used different album evidence')
    sources={n:references['sources'][n] for n in RECORDS}
    sources.update({f"W{r['track']:02d}":r for r in album['tracks']})
    if set(sources)!=set(TRACKS):
        raise ValueError('Unexpected performance inventory')
    tracks={n:arrays(WORK/'reference' if n in RECORDS else ALBUM/'features',sources[n]) for n in TRACKS}
    results={}
    for name in RECORDS:
        qual=[e for e in controls['results'][name] if e['qualified']]
        elapsed=np.array([e['relative_start_word'] for e in qual],int)
        rec=query_manifest['sources'][name]
        q=arrays(WORK,dict(file=rec['query_file'],sha256=rec['query_sha256']))
        original={r['relative_start_word']:r for r in previous['results'][name]['windows'] if r['qualified']}
        if set(elapsed)!=set(original) or len(qual)!={'170940':6,'173139':29}[name]:
            raise ValueError('Qualification differs')
        panel={}
        for track,ref in tracks.items():
            table=[]
            scores=[]
            for start,item in zip(elapsed,qual):
                local=range_query(q,start,start+500)
                value=Match(local,ref).scores()[item['metric']]
                ix=int(np.argmax(value))
                if track in RECORDS:
                    prior=original[int(start)]['metrics'][item['metric']]['by_track'][track]
                    if ix!=prior['word'] or abs(value[ix]-prior['score'])>1e-10:
                        raise ValueError('A previous within-performance optimum differs')
                row=dict(rf_start_word=int(start),reference_word=ix,score=float(value[ix]),
                         metric=item['metric'],native_word=item['absolute_start_word'])
                table.append(row)
                scores.append(value)
            origins=np.array([r['reference_word'] for r in table])-elapsed
            primary=clusters(origins,elapsed)
            top=primary['clocks'][0]
            lo,hi=top['low']-EXCLUDE,top['high']+EXCLUDE
            far=(origins<lo)|(origins>hi)
            outside=clusters(origins[far],elapsed[far])
            forced=[]
            for start,values in zip(elapsed,scores):
                offsets=np.arange(len(values))-start
                use=(offsets<lo)|(offsets>hi)
                if not np.any(use):
                    raise ValueError('Track has no distant candidate position')
                ix=int(np.argmax(np.where(use,values,-np.inf)))
                forced.append(ix)
            reretrieved=clusters(np.asarray(forced)-elapsed,elapsed)
            panel[track]=dict(best=table,clock=primary,distant_original_best=outside,
                              forced_distant_best_reference_words=forced,forced_distant_clock=reretrieved)
        results[name]=dict(elapsed_words=elapsed.tolist(),panel=panel,
                           source_iq_sha256=rec['source_iq_sha256'],query_sha256=rec['query_sha256'],
                           previous_single_window_passes=previous['results'][name]['n_window_pass'],
                           previous_pair_pass=previous['results'][name]['performance_confirmed'])
        print(name,'expected / maximum rival',panel[name]['clock']['maximum'],
              max(v['clock']['maximum'] for t,v in panel.items() if t!=name),flush=True)
    return dict(protocol_sha256=PIN,previous_result_sha256=PREVIOUS,album_manifest_sha256=ALBUM_PIN,
                reference_manifest_sha256=previous['reference_sha256'],references={n:sources[n]['sha256'] for n in TRACKS},
                captures=results)


def max_counts(times, labels):
    # Vectorized over draws and tracks. Sorting permits an exact sliding window test.
    a=np.sort(times[None,:,:]-labels[:,None,:],axis=2)
    counts=np.ones(a.shape[:2],np.int16)
    for distance in range(1,a.shape[2]):
        eligible=np.any(a[:,:,distance:]-a[:,:,:-distance]<=SPAN,axis=2)
        if not np.any(eligible):
            break
        counts[eligible]=distance+1
    return counts


def distribution(a):
    values,counts=np.unique(a,return_counts=True)
    return dict(zip(map(str,values),map(int,counts)))


def evaluate(locations):
    captures=locations['captures']
    times={}
    elapsed={}
    results={}
    for name,rec in captures.items():
        panel=rec['panel']
        elapsed[name]=np.array(rec['elapsed_words'])
        times[name]=np.array([[r['reference_word'] for r in panel[t]['best']] for t in TRACKS])
        count=max_counts(times[name],elapsed[name][None,:])[0]
        np.testing.assert_array_equal(count,[panel[t]['clock']['maximum'] for t in TRACKS])
        target=TRACKS.index(name)
        rivals=np.delete(count,target)
        other=int(rivals.max())
        t=panel[name]
        far=t['distant_original_best']['maximum']
        forced=t['forced_distant_clock']['maximum']
        n=int(count[target])
        reverse=max_counts(times[name],elapsed[name][None,::-1])[0]
        rotations=np.stack([np.roll(elapsed[name],k) for k in range(1,len(elapsed[name]))])
        rot=max_counts(times[name],rotations)
        results[name]=dict(qualified=len(elapsed[name]),named_count=n,best_other_count=other,
                           equally_best_other_tracks=[track for track,val in zip(TRACKS,count) if val==other and track!=name],
                           named_clocks=t['clock']['clocks'],strongest_distant_count=far,
                           strongest_forced_distant_count=forced,per_track_counts=dict(zip(TRACKS,map(int,count))),
                           beats_natural_and_distant=bool(n>=3 and n>max(other,far,forced)),
                           reversal_named_count=int(reverse[target]),reversal_panel_max=int(reverse.max()),
                           cyclic_rotation_named_counts=rot[:,target].tolist(),cyclic_rotation_panel_max=rot.max(axis=1).tolist())
    small='170940'
    exact=np.array(list(permutations(elapsed[small])))
    all720=max_counts(times[small],exact).max(axis=1)
    results[small]['exact_720']=dict(panel_max_histogram=distribution(all720),
                                    exceedances=int((all720>=results[small]['named_count']).sum()),
                                    p=float(np.mean(all720>=results[small]['named_count'])))
    generator=np.random.default_rng(SEED)
    indices={n:[] for n in RECORDS}
    for _ in range(9999):
        for n in RECORDS:
            indices[n].append(generator.permutation(elapsed[n]))
    panel_max={}
    for n in RECORDS:
        cases=np.array(indices[n])
        counts=np.concatenate([max_counts(times[n],cases[a:a+128]).max(axis=1) for a in range(0,len(cases),128)])
        panel_max[n]=counts
        results[n]['mc_iq_max_histogram']=distribution(counts)
    joint=np.maximum(panel_max[RECORDS[0]],panel_max[RECORDS[1]])
    for n,r in results.items():
        ge=int(np.sum(joint>=r['named_count']))
        r.update(mc_joint_exceedances=ge,mc_joint_p=(ge+1)/10000)
    return dict(protocol_sha256=PIN,previous_result_sha256=PREVIOUS,code_sha256=digest(Path(__file__)),
                seed=SEED,joint_9999_max_histogram=distribution(joint),captures=results,
                both_pass=all(r['beats_natural_and_distant'] and r['mc_joint_p']<=.05 for r in results.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_output',type=Path)
    a=p.parse_args()
    checked(HERE/'protocol.md',PIN)
    a.fresh_output.mkdir(parents=True,exist_ok=False)
    loc=full_scores()
    save(a.fresh_output/'locations.json',loc)
    result=evaluate(loc)
    result['locations_sha256']=digest(a.fresh_output/'locations.json')
    save(a.fresh_output/'result.json',result)
