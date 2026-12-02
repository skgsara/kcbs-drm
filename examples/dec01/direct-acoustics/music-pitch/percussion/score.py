"""Evaluate freeze-first percussion onsets against isolated and separated performances."""
from hashlib import sha256

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d

from measure import HERE,OUT,PROTOCOL,SECTIONS,check,hits,read,save,sha


def rho(a,b):
    a=a-a.mean(); b=b-b.mean()
    den=np.linalg.norm(a)*np.linalg.norm(b)
    return float(a@b/den) if den>1e-15 else 0.


def matched(a,b):
    """Maximal one-to-one matching for ordered event indices, within two hops."""
    i=j=both=0
    while i<len(a) and j<len(b):
        d=a[i]-b[j]
        if d< -2: i+=1
        elif d>2: j+=1
        else: i+=1;j+=1;both+=1
    return both


def event_masks(drum,other):
    mask=np.ones(len(drum),bool)
    hd,hn=hits(drum,mask),hits(other,mask)
    isolated_d=hd & ~maximum_filter1d(hn,size=9,mode='constant')
    isolated_n=hn & ~maximum_filter1d(hd,size=9,mode='constant')
    return np.stack([hd,hn,isolated_d,isolated_n])


def panel(q,mask,qhits,d,n):
    return dict(q=q,mask=mask,qhits=np.flatnonzero(qhits),d=d,n=n,ref=event_masks(d,n))


def inspect(panels,shift):
    counts=np.zeros((4,3),dtype=np.int64)
    xs=[];ds=[];ns=[]
    for p in panels:
        mask=p['mask']
        xs.append(p['q'][mask])
        ds.append(np.roll(p['d'],shift)[mask])
        ns.append(np.roll(p['n'],shift)[mask])
        for k,ev in enumerate(p['ref']):
            expected=np.flatnonzero(np.roll(ev,shift)&mask)
            counts[k] += [matched(p['qhits'],expected),len(p['qhits']),len(expected)]
    q,d,n=map(np.concatenate,(xs,ds,ns))
    rd,rn,shared=rho(q,d),rho(q,n),rho(d,n)
    norm=np.sqrt(max(0.,(1-rn**2)*(1-shared**2)))
    partial=(rd-rn*shared)/norm if norm>1e-12 else 0.
    norm_n=np.sqrt(max(0.,(1-rd**2)*(1-shared**2)))
    partial_n=(rn-rd*shared)/norm_n if norm_n>1e-12 else 0.
    def report(row):
        m,query,target=map(int,row)
        return dict(matches=m,query=query,target=target,precision=m/max(1,query),recall=m/max(1,target),
                    f1=2*m/max(1,query+target))
    return dict(drum_strength=rd,non_drum_strength=rn,drum_partial=float(partial),
                non_drum_partial=float(partial_n),ref_drum_to_non_drum=shared,events=dict(
                    zip(('drum','non_drum','isolated_drum','isolated_non_drum'),map(report,counts),strict=True)))


def evaluate(panels):
    n=min(len(x['q']) for x in panels)
    align=inspect(panels,0)
    null=[inspect(panels,shift) for shift in range(50,n-50+1)]
    def q95(x): return float(np.quantile(x,.95))
    counts=dict(n=len(null),minimum_seconds=1.,maximum_seconds=(n-50)/50)
    for k in ('drum_strength','non_drum_strength','drum_partial','non_drum_partial'):
        counts[k]=q95([a[k] for a in null])
    for role in ('drum','non_drum','isolated_drum','isolated_non_drum'):
        counts[role+'_f1']=q95([a['events'][role]['f1'] for a in null])
        counts[role+'_recall']=q95([a['events'][role]['recall'] for a in null])
    drum=align['events']['drum']; alone=align['events']['isolated_drum']
    criterion=dict(at_least_15_reference_hits=drum['target']>=15,
        beat_displaced_f1_by_005=drum['f1']>counts['drum_f1']+.05,
        aligned_strength=align['drum_strength']>.20 and align['drum_strength']>counts['drum_strength'],
        aligned_partial=align['drum_partial']>.12 and align['drum_partial']>counts['drum_partial'],
        at_least_10_isolated_hits=alone['target']>=10,
        isolated_hit_capture=alone['recall']>counts['isolated_drum_recall'])
    return dict(aligned=align,shifted_95th=counts,minus_two=inspect(panels,-100),plus_two=inspect(panels,100),
                criteria=criterion,meets_performance_criteria=all(criterion.values()))


def studio():
    sealed=read(OUT/'calibration-references.json')
    rows={}
    for k,v in sealed['rows'].items():
        with np.load(check(OUT/(k+'-calibration.npz'),v['sha256'])) as z:
            n=len(z['drum'])
            mask=np.ones(n,bool); mask[:7]=False; mask[-7:]=False
            q=panel(z['query'],mask,hits(z['query'],mask),z['true_drum'],z['true_non_drum'])
            est=panel(z['drum'],mask,hits(z['drum'],mask),z['true_drum'],z['true_non_drum'])
            rows[k]=dict(source=v['source'],estimated_drum=evaluate([est]),mixture_query=evaluate([q]))
    r=[v['estimated_drum']['aligned'] for v in rows.values()]
    drumcorr=float(np.median([a['drum_strength'] for a in r]))
    better=sum(a['drum_strength']>a['non_drum_strength'] for a in r)
    return dict(tracks=rows,drum_strength_median=drumcorr,drum_above_non_drum=better,passed=drumcorr>.5 and better>=6)


def render(label,row,panels):
    """Emit only the pre-sealed query clicks at their native word centres."""
    click=np.sin(2*np.pi*1100*np.arange(640)/32000)*np.hanning(640)
    chunks=[]
    for name in panels:
        with np.load(check(OUT/(name+'-query.npz'),row[name]['query_sha256'])) as z:
            active=z['hits']; mask=z['eligible']
            assert not (active&~mask).any()
            wave=np.zeros((len(mask),640),dtype='<i2')
            wave[active]=np.rint(11000*click).astype('<i2')
            chunks.append(wave.ravel())
    x=np.concatenate(chunks)
    path=HERE/(label+'-onsets.flac')
    sf.write(path,x,32000,subtype='PCM_16')
    y,rate=sf.read(path,dtype='int16')
    np.testing.assert_array_equal(y,x)
    assert rate==32000
    return dict(file=path.name,sha256=sha(path),signed_pcm_sha256=sha256(x.tobytes()).hexdigest(),seconds=len(x)/32000)


def main():
    check(HERE/'protocol.md',PROTOCOL)
    query=read(OUT/'queries.json')
    ref=read(OUT/'performance-references.json')
    assert query['reader']==sha(HERE/'measure.py') and ref['queries']==sha(OUT/'queries.json')
    calibration=studio()
    panels={}
    rows={}
    for name in SECTIONS:
        with np.load(check(OUT/(name+'-query.npz'),query['rows'][name]['query_sha256'])) as q, \
             np.load(check(OUT/(name+'-reference.npz'),ref['rows'][name]['sha256'])) as r:
            panels[name]=panel(q['onset'],q['eligible'],q['hits'],r['drum'],r['non_drum'])
    groups={k:[k] for k in SECTIONS}
    groups['cd-pooled']=['cd-primary','cd-second']
    for name,labels in groups.items():
        v=evaluate([panels[k] for k in labels])
        v['drum_timing_attributed']=calibration['passed'] and v['meets_performance_criteria']
        if v['drum_timing_attributed']:
            v['clicks']=render(name,query['rows'],labels)
        rows[name]=v
        print(name,v['drum_timing_attributed'],flush=True)
    save(HERE/'results.json',dict(protocol=PROTOCOL,scorer=sha(__file__),query=query,
         reference=ref,studio_reference=read(OUT/'calibration-references.json'),calibration=calibration,performance=rows))


if __name__=='__main__':
    main()
