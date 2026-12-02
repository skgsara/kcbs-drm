"""Test prospectively timed additional repetitions of one IQ-only estimated passage."""

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import maximum_filter1d

from analysis import HERE,WORK,digest,features,read,reference,save

REGISTER="cadcea54db998428ba1d8d3aa0b7129886444c9f544fd7a716c16af8cf3e004f"
LENGTH=525
RANGES=((1515,1610),(2245,2315),(3115,3185))


class CommonMaskScorer:
    """Sum the Pearson sufficient statistics on intersecting received samples."""
    def __init__(self,x,valid):
        self.fft_size=next_fast_len(len(x)+LENGTH-1)
        self.n=len(x)-LENGTH+1
        values=x-x[valid].mean(axis=0)
        self.x=rfft(values*valid[:,None],self.fft_size,axis=0)
        self.x2=rfft(values**2*valid[:,None],self.fft_size,axis=0)
        self.v=rfft(valid.astype(float),self.fft_size)[:,None]

    def apply(self,y,valid):
        nfft=self.fft_size
        sl=slice(LENGTH-1,LENGTH-1+self.n)
        def inverse(freq):
            return irfft(freq,nfft,axis=0)[sl]
        y=y-y[valid].mean(axis=0)
        m=valid[:,None]
        v=rfft(m[::-1].astype(float),nfft,axis=0)
        a=rfft((y*m)[::-1],nfft,axis=0)
        b=rfft((y*y*m)[::-1],nfft,axis=0)
        count=np.rint(inverse(self.v*v))
        denominator=np.maximum(count,1)
        sx=inverse(self.x*v)
        sy=inverse(self.v*a)
        vx=np.maximum(0,inverse(self.x2*v)-sx*sx/denominator)
        vy=np.maximum(0,inverse(self.v*b)-sy*sy/denominator)
        cov=inverse(self.x*a)-sx*sy/denominator
        div=np.sqrt(vx*vy)
        r=np.divide(cov,div,where=div>1e-5*count,out=np.zeros_like(cov)).mean(axis=1)
        r[count[:,0]<420]=-np.inf
        return r,count[:,0].astype(int)


def starts(scores):
    """Return the weakest of the three maxima at every allowed origin."""
    a=np.full((len(scores),3),-np.inf)
    for i,(lo,hi) in enumerate(RANGES):
        width=hi-lo+1
        mx=maximum_filter1d(scores,size=width,mode="constant",cval=-np.inf)
        # For even ndimage windows, the center samples [-w//2, w//2-1].
        center=lo+width//2
        a[:-center,i]=mx[center:]
        # Each entire predeclared search interval must lie within the recording.
        a[len(scores)-hi:,i]=-np.inf
    return a.min(axis=1)


def measure(x,valid,anchor_s,earliest_s):
    anchor=round(50*anchor_s)
    scorer=CommonMaskScorer(x,valid)
    y=x[anchor:anchor+LENGTH]
    m=valid[anchor:anchor+LENGTH]
    keep=(np.arange(scorer.n)>=earliest_s*50)&(np.abs(np.arange(scorer.n)-anchor)>=LENGTH)
    s,count=scorer.apply(y,m)
    s[~keep]=-np.inf
    quant=float(np.quantile(s[np.isfinite(s)],.99))
    rows=[]
    for lo,hi in RANGES:
        j=anchor+lo+int(np.argmax(s[anchor+lo:anchor+hi+1]))
        rows.append(dict(start_s=j/50,delta_s=(j-anchor)/50,valid_words=int(count[j]),
                         r=float(s[j]) if np.isfinite(s[j]) else None,
                         above_single_q99=bool(s[j]>quant)))
    score=starts(s)[anchor]
    rng=np.random.default_rng(20260317)
    null=[]
    for _ in range(199):
        ind=np.arange(LENGTH).reshape(-1,25)[rng.permutation(21)].ravel()
        shuffled,_=scorer.apply(y[ind],m[ind])
        shuffled[~keep]=-np.inf
        maxima=starts(shuffled)
        null.append(float(np.max(maxima[earliest_s*50:])))
    q99=float(np.quantile(null,.99))
    return dict(anchor_s=anchor_s,exemplar_valid_words=int(m.sum()),single_q99=quant,
                rows=rows,joint=float(score) if np.isfinite(score) else None,
                null_max_q99=q99,null_max=float(np.max(null)),
                null_exceedances=int(np.sum(np.asarray(null)>=score)),permutations=199,
                pass_all=bool(score>q99 and all(row["above_single_q99"] for row in rows)))


def main():
    if digest(HERE/"recurrence.md")!=REGISTER:
        raise ValueError("registration changed")
    refs=read(HERE/"reference/working-controls.json")["records"]
    controls={}
    for name,anchor in (("williams",1),("reiff",57.4)):
        rec=refs[name]
        path=WORK/"references"/(name+".mp3")
        if digest(path)!=rec["sha256"]:raise ValueError("reference changed")
        controls[name]=measure(*features(reference(path)),anchor,0)
    positive=read(WORK/"positive.json")
    p=WORK/positive["file"]
    if digest(p)!=positive["renderer_music_sha256"]:raise ValueError("receiver control changed")
    controls["stock-and-receiver"]=measure(*features(reference(p)),57.4,0)
    frozen=read(WORK/"frozen.json")
    if frozen["frozen_sha256"]!=digest(WORK/"frozen.npz"):raise ValueError("radio changed")
    with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
        result=measure(z["features"],z["valid"],501.44,220)
    save(HERE/"recurrence.json",dict(protocol_sha256=REGISTER,features_sha256=frozen["frozen_sha256"],
                                     controls=controls,march=result,
                                     supported=bool(all(c["pass_all"] for c in controls.values()) and result["pass_all"])))


if __name__=="__main__":
    main()
