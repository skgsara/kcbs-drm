"""Verify every projected rank, signed component and subspace on eight passive stock transmissions."""
import json
from pathlib import Path
import sys

import numpy as np

from certify import features,codebook
from probe import HERE, OUT, PARAMS, engine, prefix, ranks, digest
from read import read
sys.path.insert(0,str(HERE.parent/'next-band'))
from stock import KNOWN, authored_words


def check(name,fn):
    w,m,trace=authored_words(name)
    layout=read(w,m)
    data=prefix(w,m,layout['start'],layout['row'],fn)
    rows={int(f):(st,i) for st,(rs,*_) in data.items() for i,f in enumerate(rs)}
    count=0
    narrower=0
    affirmative=0
    pending={}
    bytag={}
    max_residual=0.
    for line in trace.open():
        if line.startswith('V '):
            t=line.split()
            n,g,k,dim,size,rank,lead=map(int,t[1:8])
            if n not in rows:
                continue
            st,i=rows[n]
            j=next((j for j,p in enumerate(PARAMS[st]) if j>=2 and p[0]==g),-1)
            if j<2:
                continue
            _,low,mask,observed,flags=data[st]
            tag=f'{st}_{j}'
            assert dim==16 and PARAMS[st][j][1:3]==(k,size)
            if observed[i,j]!=-1:
                assert lead==observed[i,j]
            width=PARAMS[st][j][-1]
            allowed,fb=ranks(flags[i,j-2],low[i,j],mask[i,j],width,size)
            coarse,_=ranks(np.ones(258,np.uint8),low[i,j],mask[i,j],width,size)
            assert rank in allowed and np.isin(allowed,coarse).all()
            vec=np.asarray(t[13:],int)
            np.testing.assert_array_equal(vec,codebook(k,size)[lead,rank])
            packed=features(k,size,int(observed[i,j]),allowed.astype('<i4').tobytes())
            assert (vec[~packed['possible']]==0).all() and (vec[packed['required']]!=0).all()
            signed=packed['signed']!=0
            assert (np.sign(vec[signed])==packed['signed'][signed]).all()
            fixed=packed['shared']!=0
            assert (vec[fixed]==packed['shared'][fixed]).all()
            v=vec/np.linalg.norm(vec)
            a=packed['affine']
            err=abs((v-a)@a)
            max_residual=max(max_residual,float(err))
            assert err<1e-6
            pending[n,g]=v
            count+=1
            narrower+=len(allowed)<len(coarse)
            affirmative+=bool(a@a>1e-10)
            bytag[tag]=bytag.get(tag,0)+1
        if line.startswith('M '):
            f=line.split()
            n=int(f[1])
            if n not in rows:
                continue
            st,_=rows[n]
            for g,*_ in PARAMS[st][2:]:
                x=np.asarray([float.fromhex(a) for a in f[2+16*g:2+16*g+16]])
                np.testing.assert_allclose(x/np.linalg.norm(x),pending.pop((n,g)),atol=2e-6)
    assert count==3*len(rows) and not pending
    return dict(layout_words=len(rows),stock_ranks_and_mapped_vectors=count,by_tag=bytag,
                rank_set_narrowed=int(narrower),affine_nonzero=int(affirmative),worst_affine_error=max_residual)


def run():
    fn=engine()
    results={n:check(n,fn) for n in KNOWN}
    receipt=dict(source_sha256=digest(Path(__file__)),prefix_engine=digest(HERE/'prefix.c'),
                 fully_clear_control_sha256=digest(HERE/'stock-control.json'),registry=results)
    (HERE/'stock-batch.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    run()
