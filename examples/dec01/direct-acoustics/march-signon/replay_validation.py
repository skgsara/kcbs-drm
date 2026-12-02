"""Measure clocked dynamics against a separately published, same-IQ approximation."""
from pathlib import Path
import numpy as np
from scipy.fft import rfft, irfft
from scipy.io import wavfile
from analysis import HERE,WORK,digest,save,read,features,reference

PROTOCOL="d3ceb7102361b173d04807583085a85b796d0a50551be0f822e07d3088fc31d0"
SOURCE="https://github.com/KoryoFront/kcbs2-drm-decode/releases/download/march-19m-quiet/KCBS2_MARCH_UNVERIFIED_REPLAY_QUIETER_32k.wav"


def circular_scores(x,y,mask):
    mask=mask[:,None].astype(float)
    n=len(x)
    count=np.sum(mask)
    a=(x-np.sum(x*mask,axis=0)/count)*mask
    y=y-np.mean(y,axis=0)
    mf=np.conj(rfft(mask,axis=0))
    yf=rfft(y,axis=0)
    sy=irfft(mf*yf,n,axis=0)
    vy=np.maximum(0,irfft(mf*rfft(y*y,axis=0),n,axis=0)-sy**2/count)
    xy=irfft(np.conj(rfft(a,axis=0))*yf,n,axis=0)
    div=np.sqrt((a*a).sum(axis=0)*vy)
    return np.mean(np.divide(xy,div,out=np.zeros_like(xy),where=div>1e-5*count),axis=1)


def main():
    if digest(HERE/"replay-validation.md")!=PROTOCOL:
        raise ValueError("registration changed")
    frozen=read(WORK/"frozen.json")
    if digest(WORK/"frozen.npz")!=frozen["frozen_sha256"]:
        raise ValueError("frozen March output changed")
    p=WORK/"references/march-quiet.wav"
    if digest(p)!="3a8974aa71dc2734338ae62c120780b851e32841c3dd546e94f705774f0c2643":
        raise ValueError("downloaded public March release differs from the pinned original")
    rate,pcm=wavfile.read(p,mmap=True)
    if rate!=32000 or pcm.dtype!=np.int16 or pcm.ndim!=1:
        raise ValueError("wrong historical release encoding")
    y,_=features(reference(p))
    origin=(25463983-25463783)*60
    with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
        x,m=z["features"],z["valid"]
    n=min(len(y)-origin,len(x))
    rng=np.random.default_rng(20260320)
    rows=[]
    null=[]
    for a in range(220*50,n,60*50):
        b=min(n,a+60*50)
        mask=m[a:b].copy()
        # The reference has no centered support at its very last timeline frame.
        if b+origin==len(y):
            mask[-1]=False
        yseg=y[origin+a:origin+b]
        scores=circular_scores(x[a:b],yseg,mask)
        shuffled=scores[rng.integers(150,len(scores)-150+1,size=999)]
        null.append(shuffled)
        rev=circular_scores(x[a:b],yseg[::-1],mask)[0]
        shift=scores[750%len(scores)]
        q99=np.quantile(shuffled,.99)
        rows.append(dict(seconds=[a/50,b/50],eligible_words=int(mask.sum()),total_words=b-a,
                         r=float(scores[0]),reference_plus15s_r=float(shift),reversed_r=float(rev),
                         shift_q99=float(q99),exceeds_q99=bool(scores[0]>q99),
                         exceeds_fixed_controls=bool(scores[0]>max(shift,rev))))
    avg=float(np.mean([t["r"] for t in rows]))
    null=np.array(null).mean(axis=0)
    pvalue=float((1+(null>=avg).sum())/(len(null)+1))
    nq=sum(t["exceeds_q99"] for t in rows)
    nf=sum(t["exceeds_fixed_controls"] for t in rows)
    result=dict(protocol_sha256=PROTOCOL,reference=dict(url=SOURCE,sha256=digest(p),bytes=p.stat().st_size,
                                                        sample_rate=rate,samples=len(pcm),offset_seconds=origin/50),
                estimate_sha256=frozen["wav_sha256"]["music"],features_sha256=frozen["frozen_sha256"],
                intervals=rows,eligible_words=sum(r["eligible_words"] for r in rows),mean_r=avg,
                mean_reversed_r=float(np.mean([r["reversed_r"] for r in rows])),
                mean_plus15_shift_r=float(np.mean([r["reference_plus15s_r"] for r in rows])),
                null_draws=len(null),null_q99=float(np.quantile(null,.99)),p=pvalue,above_individual_q99=nq,
                above_fixed_controls=nf,clocked_shape_gate=bool(pvalue<=.01 and nf*3>=2*len(rows) and nq*2>=len(rows)))
    save(HERE/"replay-validation.json",result)


if __name__=="__main__":
    main()
