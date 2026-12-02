"""Check published denominator and match counts with maximum bipartite assignments."""
import numpy as np
import soundfile as sf
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from scipy.signal import find_peaks

from measure import HERE,OUT,check,read,save,sha


def attacks(curve):
    ix,_=find_peaks(curve,height=np.quantile(curve,.75),distance=5)
    return ix


def edges(query,target):
    if not len(query) or not len(target): return 0
    rows,columns=np.nonzero(np.abs(query[:,None]-target[None,:])<=2)
    graph=csr_matrix((np.ones(len(rows),np.bool_),(rows,columns)),shape=(len(query),len(target)))
    return int((maximum_bipartite_matching(graph,perm_type='column')>=0).sum())


def single(ref,received,displacement):
    mask=received['eligible'] if 'eligible' in received else received['mask']
    x=received['onset'] if 'onset' in received else received['q']
    q=np.flatnonzero(received['hits'])
    assert mask[q].all()
    d=attacks(ref['drum']); n=attacks(ref['non_drum'])
    def exclusive(a,b):
        return np.array([i for i in a if not (np.abs(i-b)<=4).any()],dtype=int)
    counts={}
    for role,active in [('drum',d),('non_drum',n),('isolated_drum',exclusive(d,n)),
                        ('isolated_non_drum',exclusive(n,d))]:
        tgt=np.sort((active+displacement)%len(mask))
        t=tgt[mask[tgt]]
        counts[role]=np.array([edges(q,t),len(q),len(t)])
    return counts,x[mask],np.roll(ref['drum'],displacement)[mask],np.roll(ref['non_drum'],displacement)[mask]


def one(forecast,rows,paths):
    groups={k:[k] for k in paths}
    groups['cd-pooled']=['cd-primary','cd-second']
    checked=0
    for group,sections in groups.items():
        row=rows[group]
        for key,shift in (('aligned',0),('minus_two',-100),('plus_two',100)):
            parts=[single(*paths[s],shift) for s in sections]
            for role in parts[0][0]:
                m,q,t=sum(p[0][role] for p in parts)
                score=row[key]['events'][role]
                assert (m,q,t)==tuple(score[k] for k in ('matches','query','target'))
                checked+=1
            q,d,n=[np.concatenate([p[j] for p in parts]) for j in (1,2,3)]
            A=np.c_[np.ones(len(q)),n]
            a=np.column_stack([q,d])
            res=a-A@np.linalg.lstsq(A,a,rcond=None)[0]
            np.testing.assert_allclose(np.corrcoef(res.T)[0,1],row[key]['drum_partial'],atol=1e-10)
            np.testing.assert_allclose(np.corrcoef(q,d)[0,1],row[key]['drum_strength'],atol=1e-10)
        if 'clicks' in row:
            rec=row['clicks']
            y,rate=sf.read(check(HERE/rec['file'],rec['sha256']),dtype='int16')
            assert rate==32000
            supported=np.concatenate([paths[s][1]['hits'] for s in sections])
            np.testing.assert_array_equal(np.any(y.reshape(-1,640)!=0,axis=1),supported)
    return dict(independent_match_query_and_target_tallies=checked,checked_partial_correlations=len(groups)*3,
                checked_drum_correlations=len(groups)*3)


def main():
    base=read(HERE/'results.json'); rows=base['performance']
    ref=base['reference']['rows']
    paths={}
    for s,v in base['query']['rows'].items():
        with np.load(check(OUT/(s+'-reference.npz'),ref[s]['sha256'])) as a, \
             np.load(check(OUT/(s+'-query.npz'),v['query_sha256'])) as b:
            paths[s]=dict(a),dict(b)
    results=dict(fixed=one(base,rows,paths))
    if (HERE/'learned-performance.json').is_file():
        trained=read(HERE/'learned-performance.json')
        for s,v in trained['seals']['sources'].items():
            with np.load(check(OUT/'studio'/(s+'-forecast.npz'),v['forecast'])) as b:
                paths[s]=paths[s][0],dict(b)
        results['learned']=one(trained,trained['results'],paths)
    if (HERE/'half-hop-results.json').is_file():
        revised=read(HERE/'half-hop-results.json')
        for method,rows in revised['performance'].items():
            for s,v in revised['coverage']['rows'].items():
                with np.load(check(OUT/'half-hop'/(s+'-queries.npz'),v['forecast'])) as b:
                    paths[s]=paths[s][0],dict(q=b[method],mask=b[method+'_mask'],hits=b[method+'_hits'])
            results['revised_'+method]=one(revised,rows,paths)
    save(HERE/'verification.json',dict(reader=sha(__file__),checks=results))


if __name__=='__main__':
    main()
