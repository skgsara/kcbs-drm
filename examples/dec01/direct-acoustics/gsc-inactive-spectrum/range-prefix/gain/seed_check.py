"""Reconstruct actual good-frame stock difference excitation and check each seed/regime."""
import json
from pathlib import Path
import sys

import numpy as np

from bound import HERE,OUT,PREFIX,REG as BOX,MEAN_OFFSET,MEAN_CODEBOOK,BAND_MEANS,LOW_SHAPE_2,engine,prefix,read,digest
from seeds import noise,legal_seeds,transform,tails,reset,check_source,counts,REG,candidates
from robust import extract as robust_extract
sys.path.insert(0,str(PREFIX.parent/'next-band'))
from stock import KNOWN,authored_words,file_map


def source(fn,name):
    w,m,trace=authored_words(name)
    src,_,_=file_map(name)
    clear=(np.fromfile(src,'<u2').reshape(-1,266)[:,2:]==0x81)
    coords=np.arange(len(w))
    f=read(w,m)
    keep=f['start']==98
    data=prefix(w,m,f['start'][keep],f['row'][keep],fn)[98]
    rs=data[0]
    stat=check_source(w,m,coords,data)
    robust,uncertain,gap=robust_extract(w,m,coords,data)
    known={int(n):i for i,n in enumerate(rs)}
    seed_trace=OUT/'seed-stock'/(name+'.trace')
    seed_states={}
    for ln in seed_trace.open():
        if ln.startswith('S '):
            n,seed,fresh,ber,diff=map(int,ln.split()[1:])
            if n in known:
                seed_states[n]=(seed,fresh,ber,diff)
    assert len(seed_states)==len(rs)
    use_reset=reset(w,m,coords,rs)
    ranks6=candidates(w[rs],m[rs],98)
    verified_resets=0
    true_shapes={}
    for ln in trace.open():
        if ln.startswith('V '):
            t=ln.split();n,g,k=map(int,t[1:4])
            if n in known and g==5:
                assert k==3
                vec=np.asarray(t[13:],int)
                i=known[n]
                seed,fresh,ber,diff=seed_states[n]
                assert ber==0 and diff<256
                if use_reset[i]:
                    assert fresh
                    tail=tails(ranks6[i].astype('<i2').tobytes(),int(w[n,29]>>7))
                    assert seed in legal_seeds(transform(vec),tail)
                    verified_resets+=1
                true_shapes[n]=vec
    assert len(true_shapes)==len(rs)
    robust_i={int(n):i for i,n in enumerate(robust['native'])}
    seed_i={int(n):i for i,n in enumerate(stat[:,0])}
    # Retrieve the known impulse direction for the fixed-axis positive tests.
    from bound import project
    fixed=project(w,m,coords,data)
    fix_i={int(n):i for i,n in enumerate(fixed['native'])}
    robust_checked=0; max_rel=0.; max_abs=0.; low_sign_rows=0; nr=0
    for ln in trace.with_name(name+'-gain.trace').open():
        if not ln.startswith('D '):
            continue
        t=ln.split();n=int(t[1])
        if n not in known:
            continue
        seed,fresh,ber,diff=seed_states[n]
        orig=true_shapes[n];e=orig@orig
        unit=orig/np.sqrt(e)
        random_allowed=np.repeat(2*(orig.reshape(8,2)**2).sum(axis=1)<e,2)
        noisy=unit+random_allowed*noise()[seed]
        index=int(clear[n,84:89]@(1<<np.arange(4,-1,-1)))
        mean=MEAN_CODEBOOK[int(w[n,9])>>2]+MEAN_OFFSET[0]
        h=(LOW_SHAPE_2[index,2]+BAND_MEANS[6])+(mean-np.float32(6)*np.float32(3.5/20)/16)
        expected=10.**float(h)*noisy/np.sqrt(.01+noisy@noisy)
        d=np.array([float.fromhex(v) for v in t[2+80:2+96]])
        err=abs(expected-d).max()
        scale=max(1.,float(np.linalg.norm(d)))
        max_rel=max(max_rel,err/scale);max_abs=max(max_abs,err)
        assert err/scale<1e-5,(name,n,seed,fresh,expected,d)
        if n in seed_i:
            direction=fixed['axis'][fix_i[n]]
            obs=stat[seed_i[n]]
            if obs[2] or obs[6]:
                assert d@direction>0
                low_sign_rows+=1
        if n in robust_i:
            k=robust_i[n]
            projection=d@robust['axis'][k]
            lo,hi=robust['bounds'][k]
            assert lo-1e-5*max(abs(lo),1.)<=projection<=hi+1e-5*max(abs(hi),1.)
            robust_checked+=1
        nr+=1
    assert nr==len(rs)
    return dict(**counts(stat),fully_reconstructed_stock_vectors=nr,stock_confirmed_seed_resets=verified_resets,
                stock_max_absolute_difference=max_abs,stock_max_relative_to_band_norm=max_rel,
                seed_positive_stock_checks=low_sign_rows,other_direction_positive_checks=robust_checked,
                maximum_lp_duality_gap=gap)


def run():
    seal=json.loads((HERE/'seeds.json').read_bytes())
    robust=json.loads((HERE/'robust-seal.json').read_bytes())
    assert seal['protocol_sha256']==REG and robust['archive_sha256']==digest(OUT/'nov28-robust.npz')
    statuses={n:source(fn,n) for fn in (engine(),) for n in KNOWN}
    rec=dict(verifier=digest(Path(__file__)),source_seed_control=digest(HERE/'observed-seeds.json'),
             seed_forecast=digest(HERE/'seeds.json'),robust_forecast=digest(HERE/'robust-seal.json'),sources=statuses)
    (HERE/'seed-stock.json').write_text(json.dumps(rec,indent=2)+'\n')


if __name__=='__main__':
    run()
