"""Rank the two independently archived programmes and compare intact chronological windows."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

from search import Match, arrays, best, range_query, shuffled
from study import HERE, WORK, PROTO, RECORDS, checked, digest, read, save

METRICS=('rhythm','pitch','combined')


def load_inputs():
    controls=read(WORK/'controls.json')
    forecast=read(checked(WORK/'queries.json',controls['queries_sha256']))
    reference=read(WORK/'references.json')
    assert controls['search_sha256']==digest(HERE/'search.py') and reference['controls_sha256']==digest(WORK/'controls.json')
    assert forecast['protocol_sha256']==reference['protocol_sha256']==controls['protocol_sha256']==PROTO
    return controls,forecast,reference


def targets(reference):
    return {n:arrays(WORK/'reference',reference['sources'][n]) for n in RECORDS}


def score_window(job):
    name,item,ref,query_pin=job
    with np.load(checked(WORK/(name+'-query.npz'),query_pin)) as z:
        query=range_query(z,item['relative_start_word'],item['relative_start_word']+500)
    order=shuffled(2026120343+item['relative_start_word']//500+(0 if name=='170940' else 6))
    metrics={}
    maxima=[]
    for key,reference in targets(ref).items():
        search=Match(query,reference)
        metrics[key]=search.scores()
        if item['qualified']:
            maxima.append(search.permutations(order,item['metric']))
    row=dict(relative_start_word=item['relative_start_word'],absolute_start_word=item['absolute_start_word'],
             received=item['received'],rhythm_words=item['rhythm'],pitch_words=item['pitch'],
             metric=item['metric'],qualified=item['qualified'],
             metrics={m:best(metrics,m) for m in METRICS})
    if maxima:
        row['search_maxima']=np.max(maxima,axis=0).tolist()
    file=WORK/'scores'/f"{name}-{item['relative_start_word']:05d}.json"
    save(file,row)
    print(name,item['relative_start_word'],flush=True)


def isolated(offsets,tol=15):
    if len(offsets)<2:return []
    # Exact pairwise clock condition; do not chain a sequence of marginally close points.
    pairs=[]
    for i,(index,ofs) in enumerate(offsets):
        for k,other in offsets[i+1:]:
            if abs(ofs-other)<=tol:
                pairs.append(dict(first_index=index,second_index=k,origin_difference_words=int(other-ofs)))
    return pairs


def history(ref):
    tracks=targets(ref)
    historical={}
    for name in ('old-170940','old-173139','old-short'):
        source=arrays(WORK/'reference',ref['sources'][name])
        extent=len(source['hz'])
        width=extent if name=='old-short' else 500
        out=[]
        for start in range(0,extent-width+1,width):
            q=range_query(source,start,start+width)
            q['valid']=np.ones(width,dtype=bool)
            result=best({n:Match(q,r).scores() for n,r in tracks.items()},'combined')
            expected='173139' if name=='old-short' else name[4:]
            out.append(dict(reference_start_word=start,origin_word=result['start_word']-start,ranking=result,
                            named_track_won=result['track']==expected and result['score']>result['other_track_score']))
        links=isolated([(i,x['origin_word']) for i,x in enumerate(out) if x['named_track_won']])
        historical[name]=dict(windows=out,clock_consistent_pairs=links)
    short=historical['old-short']['windows'][0]['ranking']
    old=historical['old-173139']['windows']
    historical['short_join']=dict(known_mp3_word=2940, measured_performance_word=short['start_word'],
                                  candidate_old_origins=[r['origin_word'] for r in old if r['named_track_won']],
                                  differences_words=[short['start_word']-2940-r['origin_word'] for r in old])
    return historical


def measure(args):
    controls,forecast,ref=load_inputs()
    if args.stage=='historical':
        save(WORK/'historical.json',dict(protocol_sha256=PROTO,reference_sha256=digest(WORK/'references.json'),
                                        scoring_sha256=digest(Path(__file__)),results=history(ref)))
        return
    if args.stage=='windows':
        (WORK/'scores').mkdir(exist_ok=True)
        jobs=[(name,row,ref,forecast['sources'][name]['query_sha256']) for name in RECORDS for row in controls['results'][name]
              if row['eligible'] and not (WORK/'scores'/f"{name}-{row['relative_start_word']:05d}.json").exists()]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(score_window,jobs))
        return
    results={}
    for name in RECORDS:
        rows=[]
        for item in controls['results'][name]:
            if item['eligible']:
                src=WORK/'scores'/f"{name}-{item['relative_start_word']:05d}.json"
                r=read(src)
                assert r['qualified']==item['qualified'] and r['metric']==item['metric']
                rows.append(r)
            else:
                rows.append(dict(relative_start_word=item['relative_start_word'],received=item['received'],qualified=False,
                                 reason='insufficient_contiguous_rhythm_support'))
        qualifies=[r for r in rows if r.get('qualified')]
        family=np.max([r['search_maxima'][:-1] for r in qualifies],axis=0)
        for row in rows:
            if 'metrics' not in row:continue
            m=row['metrics'][row['metric']]
            row['primary_search']=m
            row['album_minus_native_word']=int(m['start_word']-row['absolute_start_word'])
            if not row['qualified']:continue
            shuffled_max=np.array(row.pop('search_maxima'))
            row['within_query_null_maximum']=float(shuffled_max[:-1].max())
            row['within_query_p']=(1+int(np.sum(shuffled_max[:-1]>=m['score'])))/100
            row['two_second_shift_maximum']=float(shuffled_max[-1])
            row['family_p']=(1+int(np.sum(family>=m['score'])))/100
            row['independent_window_pass']=bool(m['track']==name and m['score']>max(m['other_track_score'],m['disjoint_score'])
                                                 and row['family_p']<=.01)
        pairs=isolated([(r['relative_start_word']//500,r['album_minus_native_word']) for r in rows if r.get('independent_window_pass')])
        results[name]=dict(windows=rows,null_family_maxima=family.tolist(),
                           independent_qualified=len(qualifies),n_window_pass=sum(r.get('independent_window_pass',False) for r in rows),
                           clock_consistent_pairs=pairs,performance_confirmed=bool(pairs))
    save(WORK/'result.json',dict(protocol_sha256=PROTO,search_sha256=digest(HERE/'search.py'),
                                score_sha256=digest(Path(__file__)),queries_sha256=digest(WORK/'queries.json'),
                                controls_sha256=digest(WORK/'controls.json'),reference_sha256=digest(WORK/'references.json'),
                                historical_sha256=digest(WORK/'historical.json'),results=results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('windows','historical','summarize'))
    p.add_argument('--workers',type=int,choices=(1,2,3),default=2)
    measure(p.parse_args())
