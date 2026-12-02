"""Write sparse signed residual projections on native coordinates for a real IQ reception."""
import argparse
from collections import Counter
import json
import numpy as np
from threadpoolctl import threadpool_limits
import geometry as g

def run(path,output):
    books=g.tables(g.WORK/'public.bin')
    cache={}; ranks={}
    with np.load(path,allow_pickle=False) as archive:
        w,mask=(archive[k].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
        ticks=archive['ticks']
        coords=np.repeat(ticks,20)*20+np.tile(np.arange(20),len(ticks))
    rows=[]; counts=Counter(); ext=Counter()
    errors=[]
    sigma=np.loadtxt(g.WORK/'predictors.txt')[:8,2]
    for i,(word,known) in enumerate(zip(w,mask)):
        key=g.key(word,known)
        if key is None:continue
        ext[(g.NAMES[key[0]],'BWE' if word[0]&4 else 'TBE')]+=1
        if key[0]!=1:continue
        if key not in cache: cache[key]=g.describe(key,books,ranks)
        row=cache[key]
        if row['joint_invariant_dimensions']<=0: continue
        P=row['projector']
        if not np.allclose(P,P.T,rtol=0,atol=1e-12) or not np.allclose(P@P,P,rtol=0,atol=1e-12):
            raise ValueError('Invalid orthogonal projector')
        counts['joint']+=1
        counts['signed']+=row['joint_signed_norm']>1e-6
        regular, vectors,_=g.possible(key,books,ranks)
        assert len(regular)==1
        discrepancy=np.linalg.norm((vectors+regular[0])@P-row['projection'],axis=1)
        errors.append(float(discrepancy.max()))
        # Where the rank is exactly seven, the known functional often has
        # coefficients +/-1 after removal of the stock diagonal lattice scale.
        if row['nullity']==1:
            _,v=np.linalg.eigh(P)
            normal=v[:,-1]
            simple=normal*sigma
            nz=np.abs(simple)>1e-8
            normalized=simple/max(np.abs(simple[nz]))
            if np.all(np.abs(np.abs(normalized[nz])-1)<5e-7):
                counts['unit_signed_sum_in_scaled_coordinates']+=1
        rows.append((int(coords[i]),int(word[0]),int(row['rank']),int(row['joint_invariant_dimensions']),
                     row['q_candidates'],row['projection'],P))
    count=len(rows)
    np.savez_compressed(output,native_word=np.array([r[0] for r in rows],dtype='<i8'),
        mode_octet=np.array([r[1] for r in rows],'u1'),affine_rank=np.array([r[2] for r in rows],'u1'),
        joint_dimensions=np.array([r[3] for r in rows],'u1'),compatible_low_vectors=np.array([r[4] for r in rows],'<u4'),
        signed_residual_hz=np.array([r[5] for r in rows],'<f8').reshape(count,8),
        orthogonal_projector=np.array([r[6] for r in rows],'<f8').reshape(count,8,8))
    signed=np.array([np.linalg.norm(r[5]) for r in rows if np.linalg.norm(r[5])>1.e-6])
    return dict(projection_sha256=g.digest(path),sparse_sha256=g.digest(output),joint_constraints=count,
                nonzero_signed_joint_fields=int(counts['signed']),simple_scaled_unit_signed_sums=int(counts['unit_signed_sum_in_scaled_coordinates']),
                layouts_by_extension={f'{k[0]}_{k[1]}':int(v) for k,v in ext.items()},
                nonzero_residual_norm_hz_five_quantiles=np.quantile(signed,[0,.25,.5,.75,1]).tolist() if len(signed) else [],
                worst_compatible_table_violation_hz=max(errors,default=None))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('direct_slots',type=g.Path)
    parser.add_argument('new_sparse_file',type=g.Path)
    parser.add_argument('new_receipt',type=g.Path)
    args=parser.parse_args()
    if args.new_sparse_file.exists() or args.new_receipt.exists():
        raise FileExistsError('Use new output paths')
    with threadpool_limits(1): receipt=run(args.direct_slots,args.new_sparse_file)
    with args.new_receipt.open('x') as fd:
        json.dump(receipt,fd,indent=2,allow_nan=False);fd.write('\n')
