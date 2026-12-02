"""Independent scalar, signed oscillator and IQ-source audit for the broadcast pitch study."""
import hashlib, json, math, sys, wave
from pathlib import Path
import numpy as np


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def ok(v): return math.isfinite(v) and v>0


def hit(a,b):
    return ok(a) and ok(b) and abs(1200*math.log2(float(a)/float(b)))<=100


def freq_equal(a,b):
    a,b=np.asarray(a),np.asarray(b)
    ma,mb=np.isfinite(a)&(a>0),np.isfinite(b)&(b>0)
    np.testing.assert_array_equal(ma,mb)
    np.testing.assert_allclose(a[ma],b[ma],rtol=1e-6,atol=1e-5)


def tone(path,hz):
    with wave.open(str(path)) as w:
        assert (w.getframerate(),w.getsampwidth(),w.getnchannels())==(32000,2,1)
        data=w.readframes(w.getnframes())
    pcm=np.frombuffer(data,'<i2').reshape(-1,640)
    assert len(pcm)==len(hz)
    errors=[]; no_period=0; supported=0; peaks=[]
    for samples,f in zip(pcm,hz):
        if not ok(f):
            assert not np.any(samples)
            continue
        supported+=1; y=samples.astype(float)
        assert np.any(y) and np.max(abs(y))<=8192
        peaks.append(int(np.max(abs(y))))
        # Positive raised-sine gain leaves crossing times fixed. Exclude edge zero samples.
        y=y[2:-2]; periods=[]
        for sign in [1.,-1.]:
            z=sign*y;k=np.flatnonzero((z[:-1]<=0)&(z[1:]>0))
            if len(k)>=2:
                t=k-z[k]/(z[k+1]-z[k]);periods.extend(np.diff(t).tolist())
        if periods:errors.append(abs(1200*math.log2(32000/np.median(periods)/f)))
        else:no_period+=1
    assert supported and errors and np.median(errors)<1 and np.mean(np.asarray(errors)<=100)>.99
    return dict(file_sha256=digest(path),signed_pcm_sha256=hashlib.sha256(data).hexdigest(),samples=len(data)//2,word_count=len(hz),supported_words=supported,exact_zero_words=len(hz)-supported,word_peak_min_max=[min(peaks),max(peaks)],frequency_measurable=len(errors),fewer_than_two_same_direction_crossings=no_period,within_100_cents=sum(bool(e<=100) for e in errors),absolute_cents_median_max=[float(np.median(errors)),float(max(errors))])


def count(x,y):
    p=[i for i,(a,b) in enumerate(zip(x,y)) if ok(a) and ok(b)];n=len(p)
    correct=sum(hit(x[i],y[i]) for i in p);null=[]
    for shift in range(1,n):
        moved=[p[(j-shift)%n] for j in range(n)]
        if all(abs(a-b)>=50 for a,b in zip(p,moved)):
            null.append(sum(hit(x[a],y[b]) for a,b in zip(p,moved)))
    local={'n':0,'correct':0,'wrong':0}
    for group in sorted({i//200 for i in p}):
        s=[i for i in p if i//200==group]
        if len(s)<4:continue
        local['n']+=len(s);local['correct']+=sum(hit(x[i],y[i]) for i in s)
        local['wrong']+=sum(hit(x[i],y[s[(j-len(s)//2)%len(s)]]) for j,i in enumerate(s))
    quant=float(np.quantile(null,.95)/n) if null else None
    tail=(1+sum(v>=correct for v in null))/(1+len(null))
    passed=bool(n>=75 and len(null)>=19 and correct/n>.4 and correct/n>=quant+.1 and tail<.05)
    return dict(n=n,correct=correct,eligible_shifts=len(null),displaced_fraction_95=quant,exact_upper_tail=tail,local=local,passed=passed),null


def main(root):
    here=Path(__file__).resolve().parent;refpath=root/'measurements.npz'
    ctl=root/'conditional.json' if (root/'conditional.json').exists() else here/'conditional.json'
    record=json.loads(ctl.read_text())['panels'];outputs={};origin=2634849060
    with np.load(root/'pitch.npz',allow_pickle=False) as a,np.load(root/'extended.npz',allow_pickle=False) as b,np.load(root/'single-iq/speech-pitch-001.npz',allow_pickle=False) as c:
        original,extended,source=np.array(a['hz']),np.array(b['hz']),c['source_class']
        fam,extfam=a['family'],b['family']
        assert int(a['origin'].item())==int(b['origin'].item())==origin and len(original)==len(extended)==14840
        ix=c['native_word'].astype('i8')-origin
        assert np.all(np.diff(ix)>0) and np.all((ix>=0)&(ix<len(original)))
        freq_equal(extended[ix],c['hz']);np.testing.assert_array_equal(extfam[ix],source)
        freq_equal(b['third'][ix],c['generic_third_subframe_hz'])
        keep=(extfam==1)|(extfam==2)
        freq_equal(original[keep],extended[keep]);np.testing.assert_array_equal(fam[keep],extfam[keep]);assert not np.any(np.isfinite(original[~keep])&(original[~keep]>0))
        missing=np.ones(len(original),bool);missing[ix]=False
        assert not np.any(np.isfinite(extended[missing])&(extended[missing]>0))
    tones={'original':tone(root/'pitch.wav',original),'extended':tone(root/'extended.wav',extended),'single_iq':tone(root/'single-iq/speech-pitch-001.wav',extended)}
    assert tones['extended']['signed_pcm_sha256']==tones['single_iq']['signed_pcm_sha256']
    with np.load(refpath,allow_pickle=False) as z:
        for panel in ('57-76','95-114','38-51','76-95','6-12','54-57'):
            a,b=map(int,panel.split('-'));f=z[panel+'_reference'];assert len(f)==(b-a)*50
            freq_equal(original[a*50:b*50],z[panel+'_native']);outputs[panel]={}
            for arm in ('native','tone'):
                ours,shifts=count(z[panel+'_'+arm],f);old=record[panel][arm]
                for key in ('n','correct','eligible_shifts','passed'):assert ours[key]==old[key],(panel,arm,key,ours[key],old[key])
                for key in ('n','correct','wrong'):assert ours['local'][key]==old['local'][key],(panel,arm,key,ours['local'],old['local'])
                for key in ('displaced_fraction_95','exact_upper_tail'):
                    if old[key] is None:assert ours[key] is None or not shifts
                    else:assert math.isclose(ours[key],old[key],abs_tol=1e-12),(panel,arm,key,ours[key],old[key])
                outputs[panel][arm]={**ours,'eligible_shift_hits':shifts}
    receipt=dict(query_origin=origin,native_words=len(original),source_rows=len(ix),measurement_sha256=digest(refpath),conditional_sha256=digest(ctl),verifier_sha256=digest(Path(__file__)),tones=tones,panels=outputs)
    (here/'independent.json').write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main(Path(sys.argv[1]))
