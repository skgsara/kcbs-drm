"""Receive conservative TCX20 lattice coordinates and contiguous endpoint intervals in Hz."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent/"lsf-codebook-intervals"))
from marginal import BoundaryRanks, circular_statistics
sys.path.insert(0,str(ROOT/"scripts"))
from evs_lsf_endpoint_bounds import _stabilized_bounds

REGISTRATION = "f81802b08678358da46b9f1b6224be7cf9d45ce24463c2e13eaf6c549b389d8c"
CODEC_LEGAL = np.stack((70*np.arange(1,17), 6400-70*np.arange(16,0,-1)))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@dataclass
class Branch:
    width: int
    first: np.ndarray
    second: np.ndarray


def public_tables(work):
    src = ROOT/"work/ref/evs/src/c-code"
    exe = work/"public-tcx-tables"
    subprocess.run(["cc","-O2","-std=gnu99","-ffunction-sections","-fdata-sections",
                    *["-I"+str(src/lib) for lib in ("lib_com","lib_dec","lib_enc")],HERE/"tables.c",
                    *[src/"lib_com"/f for f in ("mslvq_com.c","lsf_tools.c","tools.c","rom_com.c")],
                    "-Wl,--gc-sections","-lm","-o",exe],check=True)
    raw = subprocess.check_output([exe])
    ptr = 0
    def read(count, dtype):
        nonlocal ptr
        data = np.frombuffer(raw,dtype,count,ptr)
        ptr += data.nbytes
        return data
    mean,pred,coarse = read(16,"=f4"),read(16,"=f4"),read(16*16,"=f4").reshape(16,16)
    branches = []
    for idx in range(2):
        safe,width,nfirst,nsecond = map(int,read(4,"=u4"))
        if safe != idx or width != (26 if safe else 30) or nsecond != (1617 if safe else 20897):
            raise ValueError("unexpected TCX quantizer")
        branches.append(Branch(width,read(8*nfirst,"=f4").reshape(-1,8),read(8*nsecond,"=f4").reshape(-1,8)))
    if ptr != len(raw) or np.any((pred < 0) | (pred > 1)):
        raise ValueError("unexpected tables")
    return mean.astype(float),pred.astype(float),coarse.astype(float),branches


def lattice_mask(words, masks, start, width):
    values = np.zeros(len(words),np.int64)
    known = np.zeros_like(values)
    for limb in (0,15):
        length = min(15,width-limb)
        for k in range(length):
            octet,bit = divmod(start+limb+k,8)
            pos = limb+length-1-k
            flag = masks[:,octet].astype(np.int64)
            known |= flag << pos
            values |= ((words[:,octet] >> (7-bit) & 1)*flag) << pos
    return values,known


def conditional(words, mask, book, start):
    base, known = lattice_mask(words,mask,start,book.width)
    first,second = book.first, book.second
    d = len(second)
    low = base//d
    high = (base | (((1<<book.width)-1) ^ known))//d
    legal = high < len(first)
    out = np.zeros((len(words),2,16))
    for m in np.unique(known):
        rows = np.flatnonzero(known == m)
        ranks = BoundaryRanks(len(first),d,book.width,int(m))
        residues = circular_statistics(second,book.width,int(m))
        for j in rows:
            if low[j] >= len(first):
                continue
            a,b = low[j],min(high[j],len(first)-1)
            counts = ranks.counts(a,b,base[j])
            vectors = first[a:b+1][counts>0]
            if not len(vectors):
                continue
            out[j,:, :8] = [vectors.min(axis=0),vectors.max(axis=0)]
            out[j,:,8:] = residues[base[j]%d,[0,2]]
            if not legal[j]:
                out[j,0] = np.minimum(out[j,0],0)
                out[j,1] = np.maximum(out[j,1],0)
    return out,legal


def project(words, mask, coords, tables):
    """Return sparse native indices, residual boxes, absolute endpoints and validity flags.

    Residual boxes are the union of both overlaps and both branches. Absolute
    endpoints require a preceding ordinary, in-range TCX frame on the same clock.
    """
    words,mask,coords = map(np.asarray,(words,mask,coords))
    if (words.ndim!=2 or words.dtype!=np.uint8 or words.shape[1]!=33 or mask.shape!=words.shape
            or mask.dtype!=bool or coords.shape!=(len(words),) or coords.dtype.kind not in "iu"
            or np.any(coords[1:]<=coords[:-1])):
        raise ValueError("expected ordered native coordinates and uint8/bool octet arrays")
    at = np.flatnonzero(mask[:,0] & (words[:,0]>=0xfc))
    w,m = words[at],mask[at] & (np.arange(33)%3!=1)
    mean,pred,coarse,books = tables
    branch_boxes,valid=[],np.ones(len(at),bool)
    for safe,book in enumerate(books):
        short,valid_short=conditional(w,m,book,11+4*safe)
        long,valid_long=conditional(w,m,book,12+4*safe)
        branch_boxes.append(np.stack([np.minimum(short[:,0],long[:,0]),np.maximum(short[:,1],long[:,1])],axis=1))
        valid &= valid_short & valid_long
    ar,sn = branch_boxes
    max_box = np.stack([np.minimum(ar[:,0],sn[:,0]),np.maximum(ar[:,1],sn[:,1])],axis=1)
    safety = _stabilized_bounds(sn + mean + np.stack([coarse.min(axis=0),coarse.max(axis=0)]))
    endpoint = np.full_like(max_box,np.nan)
    for i in range(1,len(at)):
        if coords[at[i]] != coords[at[i-1]]+1 or not (valid[i] and valid[i-1]):
            continue
        prior = endpoint[i-1] if np.isfinite(endpoint[i-1]).all() else CODEC_LEGAL
        # A legal predictor reset can install the public mean between frames.
        prior = np.stack([np.minimum(prior[0],mean),np.maximum(prior[1],mean)])
        autoregressive = _stabilized_bounds(ar[i]+mean+(prior-mean)*pred)
        endpoint[i] = [np.minimum(autoregressive[0],safety[i,0]),np.maximum(autoregressive[1],safety[i,1])]
    return at,max_box,endpoint,valid
