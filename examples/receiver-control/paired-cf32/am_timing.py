"""Compare two separately qualified AM channels at unknown lag and global polarity."""
import json

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import butter,fftconvolve,resample_poly,sosfiltfilt

from analog import HERE,OUT,ROOT,am,measure

FS=6000


def condition(x):
    sos=butter(4,(350,2800),btype='bandpass',fs=12000,output='sos')
    return resample_poly(sosfiltfilt(sos,x),1,2)


def match(source,peer,query_seconds,eligible,limit):
    width=len(peer)-FS+1
    energy=np.r_[0,np.cumsum(peer**2)]
    mean=np.r_[0,np.cumsum(peer)]
    denom=np.sqrt(np.maximum(energy[FS:]-energy[:-FS]-(mean[FS:]-mean[:-FS])**2/FS,1e-20))
    availability=np.r_[0,np.cumsum(eligible,dtype=np.int64)]
    valid=(availability[FS:]-availability[:-FS])==FS
    delays=np.arange(-limit*FS,limit*FS+1,120,dtype=int)
    scores=[]
    thresholds=[]
    for t in query_seconds:
        lo=t*FS-FS//2
        q=source[lo:lo+FS]
        q=q-q.mean()
        cor=fftconvolve(peer,q[::-1],mode='valid')/(np.linalg.norm(q)*denom)
        ix=lo+delays
        within=(ix>=0)&(ix<width)
        both=np.full((2,len(delays)),np.nan)
        cuts=[]
        for j,sign in enumerate((1,-1)):
            signed=sign*cor
            local=maximum_filter1d(np.where(valid,signed,-np.inf),size=2*96+1,mode='constant',cval=-np.inf)
            both[j,within]=local[ix[within]]
            cuts.append(float(np.quantile(signed[valid],.99)) if np.any(valid) else None)
        both[~np.isfinite(both)]=np.nan
        scores.append(both)
        thresholds.append(cuts)
    def totals(rows):
        count=np.isfinite(rows).sum(axis=0)
        valid=(count>=4)&(count>=.5*len(rows))
        return np.where(valid,np.nansum(rows,axis=0)/np.maximum(count,1),-np.inf)
    scores=np.stack(scores)
    fit=totals(scores[::2])
    if not np.isfinite(fit).any():
        return dict(status='insufficient_fit_support',queries=len(query_seconds),passes=False)
    sign,i=np.unravel_index(np.argmax(fit),fit.shape)
    test=totals(scores[1::2,sign])
    row=dict(queries=len(query_seconds),fit_polarity=(1,-1)[sign],delay_seconds=delays[i]/FS,
             supported_fit=int(np.isfinite(scores[::2,sign,i]).sum()),supported_test=int(np.isfinite(scores[1::2,sign,i]).sum()))
    if not np.isfinite(test[i]):
        return dict(**row,status='insufficient_test_support',passes=False)
    peaks=[]
    for j in range(1,len(query_seconds),2):
        val=scores[j,sign,i]
        if not np.isfinite(val):
            continue
        t=query_seconds[j]
        lo=t*FS-FS//2
        q=source[lo:lo+FS]
        q=q-q.mean()
        cor=(1,-1)[sign]*fftconvolve(peer,q[::-1],mode='valid')/(np.linalg.norm(q)*denom)
        outside=valid&(abs(np.arange(width)-(lo+delays[i]))>FS)
        threshold=float(np.quantile(cor[outside],.99))
        peaks.append(dict(source_second=t,matched=float(val),wrong_99=threshold,hit=bool(val>=.15 and val-threshold>=.025)))
    off=np.isfinite(test)&(abs(delays-delays[i])>FS)
    rank=(1+int(np.sum(test[off]>=test[i])))/(1+int(off.sum()))
    hits=[a['source_second'] for a in peaks if a['hit']]
    span=max(hits)-min(hits) if hits else 0
    return dict(**row,status='scored',test_rank=rank,held_hits=len(hits),hit_span_s=span,held_out=peaks,
                passes=len(hits)>=4 and span>=10 and rank<=.005)


def controls():
    rng=np.random.default_rng(2026120278)
    n=50*FS
    s=rng.normal(size=n)
    delay=round(1.76*FS)
    y=np.roll(-s,delay)+.35*rng.normal(size=n)
    a=match(s,y,list(range(3,45,2)),np.ones(n,bool),5)
    b=match(s,rng.normal(size=n),list(range(3,45,2)),np.ones(n,bool),5)
    if not a['passes'] or a['fit_polarity']!=-1 or abs(a['delay_seconds']-1.76)>.025 or b['passes']:
        raise ValueError('timing controls failed')
    return dict(known=a,unrelated=b)


def run():
    synthetic=controls()
    rf=json.loads((OUT/'analog.json').read_bytes())['sources']
    peer=OUT/'6100.cf32'
    if not peer.exists():
        # Reuse the original archived source without changing its samples.
        peer.symlink_to(ROOT/'work/dec02-spectrum/simulcast-validation/6100-12k.cf32')
    audit=measure('6100','6100.cf32','1ac44532df79af572e19fc87a6fb1a1b5b6410bedd13832d519ab7665d9c4ada')
    source=condition(np.load(OUT/'am-3250.npy',allow_pickle=False))
    other=condition(np.load(OUT/'am-6100.npy',allow_pickle=False))
    query=[r['start']+1 for r in rf['3250']['regions'] if r['eligible']]
    eligible=np.repeat([r['eligible'] for r in audit['regions']],2*FS)
    matched=match(source,other,query,eligible,280)
    wrong=condition(np.load(OUT/'am-999.npy',allow_pickle=False))
    misplaced=match(wrong,other,query,eligible,280)
    return dict(protocol_sha256=am.digest(HERE/'field-protocol.md'),implementation_controls=synthetic,
                reference_sha256=audit['saved_sha256'],eligible_6100_seconds=audit['eligible_seconds'],
                qualified_3250_seconds=rf['3250']['eligible_seconds'],paired_3250_6100=matched,
                wrong_999_on_same_query_times=misplaced)


if __name__=='__main__':
    am.dump(OUT/'am-timing.json',run())
