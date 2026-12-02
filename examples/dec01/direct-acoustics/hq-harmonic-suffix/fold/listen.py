"""Apply the received harmonic copy constraints to signed, lapped high-frequency coefficients."""
from pathlib import Path
import hashlib
import json
import numpy as np

from common import HERE, ROOT, WORK, save, sha, source_bins

FIELD=ROOT/"work/dec02-spectrum"
STUDY=FIELD/"music-artist-diversity"
AC=HERE.parents[1]
HALF=AC/"music-donor-spectrum/artist-diversity/half-hop"
N=640
WINDOW=np.sin(np.pi*(np.arange(2*N)+.5)/(2*N))
BIN=np.arange(256,568)
BASIS=(np.sqrt(2./N)*np.cos(np.pi/N*(np.arange(2*N)[:,None]+.5+N/2)*(BIN+.5))).T * WINDOW
BOUND=np.array([0,55,123,207,312])
PARTITIONS=[np.unique(source_bins(x>>1,x&1),return_inverse=True)[1] for x in range(4)]

def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def alter(coef,groups):
    amp=np.array([max(1e-12,np.sqrt(np.mean(coef[a:b]**2))) for a,b in zip(BOUND[:-1],BOUND[1:])])
    scales=np.repeat(amp,np.diff(BOUND))
    norm=coef/scales
    means=np.bincount(groups,weights=norm)/np.bincount(groups)
    new=.75*norm+.25*means[groups]
    for j,(a,b) in enumerate(zip(BOUND[:-1],BOUND[1:])):
        size=np.sqrt(np.mean(new[a:b]**2))
        if size>0:
            new[a:b]*=amp[j]/size
    return new

def render(x,known,positions,ids):
    selected=[(int(t),int(i)) for t,i in zip(positions,ids,strict=True)
              if 1<=t<len(known)-1 and known[t-1:t+2].all()]
    result={}
    fs=[]
    for name,roll in (("received",0),("rotated",37)):
        y=x.astype(float)
        for t,i in selected:
            start=t*N-320
            sl=slice(start,start+1280)
            coef=BASIS@x[sl]
            new=alter(coef,np.roll(PARTITIONS[i],roll))
            y[sl]+=BASIS.T@(new-coef)
        factor=min(1.,31456./max(1.,float(abs(y).max())))
        out=np.rint(y*factor).astype("<i2")
        assert not out.reshape(-1,N)[~known].any()
        result[name]=out
        fs.append(factor)
    return result,selected,fs

def verified(p,pin):
    if sha(p)!=pin:
        raise ValueError(f"Different signed input {p}")
    return p

def inputs():
    import soundfile as sf
    records=json.loads((HALF/"forecasts.json").read_bytes())["forecasts"]
    items=json.loads((STUDY/"held-input/manifest.json").read_bytes())["sources"]
    for row in items:
        name=row["name"]
        held=verified(STUDY/"held-input"/row["file"],row["sha256"])
        with np.load(held) as z:
            words=z["words"]
        prior=records[name]
        with np.load(verified(STUDY/"half-hop/forecasts"/prior["file"],prior["sha256"])) as z:
            wav=z["corrected"].ravel()
            known=z["received"]
        ix=np.flatnonzero(words[:,0]==249)
        yield name,wav,known,ix,(words[ix,32]>>2)&3,0,dict(wave=prior["sha256"],words=row["sha256"])
    hashes=json.loads((HALF/"fingerprint-queries.json").read_bytes())
    with np.load(HERE/"radio.npz") as radio:
        for name,src,offset,count in (("duet","nov19-170940",1000,2000),("solo","nov19-final",0,5500)):
            base=FIELD/"percussion/half-hop"/(name+"-production")
            sealed=hashes["inputs"][name]
            rep=json.loads(verified(base/"report.json",sealed["report"]).read_bytes())
            item,=rep["files"]
            wave,sr=sf.read(verified(base/item["file"],sealed["wav"]),dtype="int16")
            assert sr==32000
            first=item["first_native_tick"]*20+item["first_slot"]+offset
            known=np.zeros(len(wave)//N,dtype=bool)
            for a,b in item["received_ranges"]:
                known[a:a+b]=True
            ix=radio[src+"_word"]-first
            yield name,wave[offset*N:(offset+count)*N],known[offset:offset+count],ix,radio[src+"_map_id"],first,dict(wave=sealed["wav"],projection=rep["projection_sha256"])

def main():
    out=WORK/"listening"
    out.mkdir(parents=True,exist_ok=True)
    summaries={}
    for name,wave,known,ix,ids,first,inputs_ in inputs():
        result,select,gains=render(wave,known,ix,ids)
        active=np.array([t for t,_ in select],int)
        # Store only the altered word neighborhoods as signed forecasts.
        # No band measurements or held reference samples enter this step.
        samples=np.array([wave[t*N-320:t*N+960] for t in active],dtype="<i2").reshape(-1,1280)
        arms={key:np.array([y[t*N-320:t*N+960] for t in active],dtype="<i2").reshape(-1,1280) for key,y in result.items()}
        path=out/(name+".npz")
        np.savez_compressed(path,indices=active,baseline=samples,**arms)
        summaries[name]=dict(first_native_word=first,inputs=inputs_,eligible=len(select),records=sha(path),gain=gains,
                              signed={k:digest(y) for k,y in result.items()},baseline=digest(wave))
    save(HERE/"listening-seal.json",dict(protocol=sha(HERE/"listening-protocol.md"),code=sha(Path(__file__)),
         maps=sha(HERE/"radio.npz"),sources=summaries))
if __name__=="__main__":
    main()
