"""Bound GSC residuals from two public eight-dimensional lattice tables and direct fields."""
from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/lsf-subspaces'
sys.path.insert(0,str(HERE.parent/'lsf-codebook-intervals'))
from marginal import BoundaryRanks

PROTO='8eb652c8b8092133f711ef10307b1d187835181bd514a1f61d3118489a06d192'
NAMES=('audio_safe','audio_ar','inactive_ma')
DIRECTIONS={**{f'gap{j+1}':np.eye(8)[j+1]-np.eye(8)[j] for j in range(7)},
            **{f'mean{j+1}_{j+2}':(np.eye(8)[j+1]+np.eye(8)[j])/2 for j in range(0,8,2)},
            'pair2_minus_pair1':np.array([-.5,-.5,.5,.5,0,0,0,0])}
A=np.array(list(DIRECTIONS.values()))

def digest(path):
    with path.open('rb') as fd:
        return file_digest(fd,'sha256').hexdigest()

@dataclass
class Book:
    metadata: list
    mean: np.ndarray
    regular: np.ndarray
    quotient: np.ndarray
    divisor: int
    width: int

def tables(path):
    raw=path.read_bytes()
    off=0
    def take(count,dtype):
        nonlocal off
        a=np.frombuffer(raw,dtype,count,off);off+=a.nbytes
        return a
    out=[]
    for i in range(3):
        meta=take(9,'=u4').astype(int).tolist()
        k,pred,sm,pm,total,levels,width,nq,nr=meta
        if k!=i or total!=31:
            raise ValueError('Wrong public stock table')
        mean=take(16,'=f4')
        reg=take(16*levels,'=f4').reshape(levels,16)[:,:8].astype('f8')
        q=take(8*nq,'=f4').reshape(-1,8).astype('f8')
        out.append(Book(meta,mean,reg,q,nr,width))
    if off!=len(raw):
        raise ValueError('Extra quantizer table')
    return out

def key(word,mask):
    value=int(word[0])
    if not mask[0] or value>>3 not in (13,14):
        return None
    layout=2 if value>>3==14 else 0 if value&2 else 1
    width=(26,30,26)[layout]
    places=ordinal=0
    for limb in range(0,width,15):
        n=min(15,width-limb)
        for k in range(n):
            b,j=divmod(37-width+limb+k,8)
            if mask[b]:
                shift=limb+n-k-1
                places|=1<<shift
                ordinal|=((int(word[b])>>(7-j))&1)<<shift
    n=(4,0,5)[layout]
    cv=cm=0
    for k in range(n):
        b,j=divmod(6+(layout==0)+k,8)
        cv=2*cv+int(bool(mask[b]) and ((int(word[b])>>(7-j))&1))
        cm=2*cm+int(mask[b])
    return layout,cv,cm,ordinal,places

def possible(key,books,rank_cache):
    layout,cv,cm,base,mask=key
    book=books[layout]
    lo=base//book.divisor
    hi=(base|((1<<book.width)-1-mask))//book.divisor
    ranks_key=(layout,mask)
    if ranks_key not in rank_cache:
        rank_cache[ranks_key]=BoundaryRanks(len(book.quotient),book.divisor,book.width,mask)
    rows=book.quotient[max(0,lo):min(hi+1,len(book.quotient))]
    if len(rows):
        counts=rank_cache[ranks_key].counts(lo,min(hi,len(book.quotient)-1),base)
        rows=rows[counts>0]
        valid_total=int(counts.sum())
    else:
        valid_total=0
    neutral=valid_total < rank_cache[ranks_key].total
    if neutral:
        rows=np.vstack((rows,np.zeros((1,8))))
    reg=book.regular[(np.arange(len(book.regular))&cm)==cv]
    return reg,rows,neutral

def describe(key,books,rank_cache):
    regular,lattice,neutral=possible(key,books,rank_cache)
    fixed=regular[0]+lattice[0]
    differences=np.vstack([regular-regular[0],lattice-lattice[0]])
    _,s,v=np.linalg.svd(differences,full_matrices=(len(differences)<8))
    rank=np.count_nonzero(s>max(1.,float(s.max(initial=0)))*1.e-11)
    null=v[rank:]
    projection=null.T@(null@fixed)
    projector=null.T@null
    # Exclude the subspace of coordinate axes fixed independently. Nonzero
    # projected values left here require a joint direction to express.
    single=np.r_[np.ptp(regular,axis=0)+np.ptp(lattice,axis=0)]==0
    joint=projection.copy()
    joint[single]=0.
    minima=regular.min(0)+lattice.min(0)
    maxima=regular.max(0)+lattice.max(0)
    positive=np.maximum(A,0);negative=np.minimum(A,0)
    ar,al=regular@A.T,lattice@A.T
    lower=ar.min(0)+al.min(0);upper=ar.max(0)+al.max(0)
    box=(positive-negative)@(maxima-minima)
    source=books[key[0]]
    return dict(rank=int(rank),nullity=8-int(rank),coordinate_nullities=int(single.sum()),
        joint_invariant_dimensions=8-int(rank)-int(single.sum()),projection=projection,joint_signed_norm=float(np.linalg.norm(joint)),
        projector=projector,lower=lower,upper=upper,boxwidth=box,neutral=neutral,
        q_candidates=len(lattice),regular_candidates=len(regular))
