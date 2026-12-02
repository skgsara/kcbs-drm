"""Apply joint low-LSF geometry to two previous IQ-only diversity projections."""
from collections import Counter
import json
import numpy as np
from threadpoolctl import threadpool_limits
import geometry as g

def stats(a):
    return dict(median=float(np.median(a)),p10=float(np.quantile(a,.10)),p90=float(np.quantile(a,.90)))

def run():
    books=g.tables(g.WORK/'public.bin')
    if g.digest(g.HERE/'protocol.md')!=g.PROTO:
        raise ValueError('Unrecognized registered study')
    cache={}; ranks={}; reports={}
    global_width=np.stack([np.ptp(b.regular@g.A.T,axis=0)+np.ptp(b.quotient@g.A.T,axis=0) for b in books])
    for source in ['3205','6140']:
        path=g.ROOT/'work/dec02-pitch'/(source+'-diversity')/'diversity/transport/direct-slots.npz'
        with np.load(path,allow_pickle=False) as a:
            w,m=(a[k].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
        coords=[]
        for i,(row,known) in enumerate(zip(w,m)):
            k=g.key(row,known)
            if k is None: continue
            poison=row.copy()
            poison[~known]=255-poison[~known]
            if g.key(poison,known)!=k: raise ValueError('Absent bytes changed fields')
            if k not in cache: cache[k]=g.describe(k,books,ranks)
            coords.append((i,k,cache[k]))
        collection={}
        for layout,name in enumerate(g.NAMES):
            subset=[(i,k,r) for i,k,r in coords if k[0]==layout]
            if not subset:
                collection[name]={'words':0}
                continue
            items=[r for _,_,r in subset]
            bound=np.array([r['upper']-r['lower'] for r in items])
            box=np.array([r['boxwidth'] for r in items])
            ratio=np.divide(bound,box,out=np.ones_like(box),where=box>0)
            if np.max(ratio)>1+1e-7: raise ValueError('Joint span exceeds box')
            collection[name]=dict(words=len(items),rank_histogram=Counter(r['rank'] for r in items),
                neutral_included=sum(int(r['neutral']) for r in items),
                joint_direction_words=sum(r['joint_invariant_dimensions']>0 for r in items),
                signed_joint_projection_words=sum(r['joint_signed_norm']>1.e-6 for r in items),
                marginal_joint_signed_hz=stats([r['joint_signed_norm'] for r in items]),
                contrasts={c:dict(rows_improve_25pct=int((ratio[:,j]<=.75).sum()),
                        median_joint_width_hz=float(np.median(bound[:,j])),median_box_width_hz=float(np.median(box[:,j])),
                        whole_layout_width_hz=float(global_width[layout,j]),joint_fraction_of_current_box=stats(ratio[:,j]))
                            for j,c in enumerate(g.DIRECTIONS)})
        reports[source]=dict(projection_sha256=g.digest(path),gsc_words=len(coords),layouts=collection)
        print(source,[(k,r['words'],r.get('signed_joint_projection_words',0),r.get('rank_histogram',{})) for k,r in collection.items()],flush=True)
    return dict(protocol_sha256=g.PROTO,public_tables_sha256=g.digest(g.WORK/'public.bin'),table_metadata={n:b.metadata for n,b in zip(g.NAMES,books)},radio=reports)

if __name__=='__main__':
    with threadpool_limits(1):
        result=run()
    with (g.WORK/'radio.json').open('x') as fd:
        json.dump(result,fd,indent=2,allow_nan=False)
        fd.write('\n')
