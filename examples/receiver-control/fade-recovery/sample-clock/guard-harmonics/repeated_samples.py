"""Find exact, nonconstant back-to-back repeats in stored complex signed PCM."""
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from measure import ROOT,sha

MINIMUM,MAXIMUM = 8,1024


def dynamic(block):
    pairs = np.ascontiguousarray(block).view(np.int16).reshape(-1,2)
    return len(np.unique(block)) >= 8 and np.ptp(pairs.astype(np.int32), axis=0).min() >= 32


def scan(pairs, chunk_size=131072):
    # Read one lookahead of two maximum block lengths. Each original
    # start position belongs to exactly one chunk.
    words = np.ascontiguousarray(pairs,dtype=np.int16).view(np.uint32).ravel()
    answer=[]
    for start in range(0,len(words),chunk_size):
        x=words[start:start+chunk_size+2*MAXIMUM]
        if len(x)<2*MINIMUM:
            continue
        # A repeated key in a constant run cannot identify a unique
        # position. Anchor the search on a change instead, and include
        # starts preceding that change below.
        loc=np.flatnonzero(x[1:]!=x[:-1])
        keys=(x[loc].astype(np.uint64)<<32) | x[loc+1]
        perm=np.argsort(keys,kind="stable")
        keys,loc=keys[perm],loc[perm]
        boundaries=np.flatnonzero(np.r_[True, keys[1:]!=keys[:-1], True])
        candidates=set()
        for i in np.flatnonzero(np.diff(boundaries)>1):
            ids=loc[boundaries[i]:boundaries[i+1]]
            for j,p in enumerate(ids[:-1]):
                for q in ids[j+1:np.searchsorted(ids,p+MAXIMUM,side="right")]:
                    length=int(q-p)
                    if length<MINIMUM:
                        continue
                    # Start at the first pair in the constant stretch preceding this change.
                    # Every nonconstant candidate has a first change before its end.
                    lo=int(p)
                    while lo and p-lo<length-1 and x[lo]==x[lo-1]:
                        lo-=1
                    for pos in range(lo,int(p)+1):
                        if pos<chunk_size and pos+2*length<=len(x):
                            candidates.add((pos,length))
        for pos,length in sorted(candidates):
            a=x[pos:pos+length]
            if np.array_equal(a,x[pos+length:pos+2*length]) and dynamic(a):
                answer.append((start+pos,length))
    return answer


def verify():
    rng=np.random.default_rng(202612026)
    x=rng.integers(-1400,1401,(1210,2),dtype=np.int16)
    x[190:201] = x[179:190]
    x[256:288] = x[224:256]
    x[550:590] = 0
    x[841:845] = x[840]
    x[863:885] = x[841:863]
    x=np.delete(x,np.s_[1000:1019],axis=0)
    actual=scan(x,257)
    words=x.view(np.uint32).ravel()
    truth=[]
    for p in range(len(words)-2*MINIMUM+1):
        for n in range(MINIMUM,min(MAXIMUM,(len(words)-p)//2)+1):
            if words[p]==words[p+n] and np.array_equal(words[p:p+n],words[p+n:p+2*n]) and dynamic(words[p:p+n]):
                truth.append((p,n))
    assert sorted(actual)==truth and all(case in truth for case in ((179,11),(224,32),(841,22)))
    return truth


def main():
    controls=verify()
    source=ROOT/"work/captures/6140you.wav"
    assert sha(source)=="b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b"
    raw,rate=sf.read(source,dtype="int16",always_2d=True)
    assert rate==22050 and raw.shape==(6979584,2)
    result=scan(raw)
    pairs=raw.view(np.uint32).ravel()
    blanks=np.flatnonzero(np.r_[True,pairs[1:]!=pairs[:-1],True])
    flat=np.flatnonzero(np.diff(blanks)>=16)
    out=dict(source=sha(source), rate=rate, signed_pairs=len(raw), controls=controls, variable_repeats=result,
             constant_spans_16_or_longer=[(int(blanks[k]),int(blanks[k+1]-blanks[k]),int(pairs[blanks[k]])) for k in flat],
             protocol=sha(HERE/"repeated-samples.md"),code=sha(Path(__file__)))
    (HERE/"repeated-samples.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    main()
