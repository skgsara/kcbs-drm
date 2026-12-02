"""Check transferred excitation-energy clocks against same-recording analogue sidebands."""
from pathlib import Path
import sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from listen import ROOT, digest, read, save
from evaluate import HELD, find_projection
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_acoustics import scaled_innovation_energy
PIN='6c918b672431f5bac7ab72593b2d7a1c1ded7d0dab1093791c5222efef3cd1ac'
HELD2=((152,190),(200,238),(248,286))
PUB=ROOT/'examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic'


def fields(path, first, n):
    with np.load(path,allow_pickle=False) as s:
        words,mask,ticks=(s[k] for k in ('direct_octets','direct_octet_mask','ticks'))
    coords=(20*ticks.astype('i8')[:,None]+np.arange(20)-first).ravel()
    _,v=scaled_innovation_energy(words,mask)
    out=np.full(n,np.nan);coder=np.full(n,-1)
    ok=(coords>=0)&(coords<n)&np.isfinite(v.ravel())
    out[coords[ok]]=v.ravel()[ok];coder[coords[ok]]=(words[:,:,0].ravel()[ok]>>2)
    return out,coder


def reference(wave):
    band=signal.butter(5,(200,3000),btype='bandpass',fs=12000,output='sos')
    wave=signal.sosfiltfilt(band,wave.astype(float))
    return 10*np.log10(np.maximum(1e-22,(wave[:len(wave)//240*240].reshape(-1,240)**2).mean(axis=1)))


def fit(e,c,r,a,b,lag):
    idx=np.arange(50*a,50*b,dtype=int)
    valid=(idx<len(e))&(idx+lag>=0)&(idx+lag<len(r))
    idx=idx[valid];idx=idx[np.isfinite(e[idx])]
    if len(idx)<2:return None,len(idx)
    x=e[idx].copy();y=r[idx+lag].copy();types=c[idx]
    for code in np.unique(types):
        use=types==code;x[use]-=x[use].mean();y[use]-=y[use].mean()
    return float(x@y/max(1.e-30,np.linalg.norm(x)*np.linalg.norm(y))), len(idx)


def measure(e,c,r,a,b,lag):
    val,n=fit(e,c,r,a,b,lag);mid=(a+b)//2
    halves=[fit(e,c,r,t,u,lag) for t,u in ((a,mid),(mid,b))]
    displaced=[fit(e,c,r,a,b,lag+d*50)[0] for d in (*range(-12,-1),*range(2,13))]
    controls=[v for v in displaced if v is not None]
    enough=n>=150 and all(v[1]>=30 for v in halves) and len(controls)==22
    q=float(np.quantile(controls,.99)) if controls else None
    return dict(observations=n,r=val,halves=halves,displaced=displaced,q99=q,coverage=enough,
                passed=bool(enough and val>=.25 and min(v[0] for v in halves)>=.10 and val>=q+.05))


def positive():
    # Use the authenticated November 28 upper-side demodulation and sample alignment.
    sys.path.insert(0,str(PUB.parent))
    from importlib.util import spec_from_file_location,module_from_spec
    cmp_file=ROOT/'examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/listening/compare.py'
    spec=spec_from_file_location('nov29_positive_am',cmp_file);am=module_from_spec(spec);spec.loader.exec_module(am)
    stream=am.sidebands()['upper']
    # Match the previously registered 32 kHz reference positions exactly, using 12 kHz here.
    offset=-63120-326*15/16
    g=np.arange(300*12000)+offset
    samples=np.interp(g,np.arange(len(stream)),stream,left=0,right=0)
    case=read(PUB/'estimator/forecasts.json')['files']['nov28']
    path=ROOT/case['direct']['path'];assert digest(path)==case['direct']['sha256']
    e,c=fields(path,case['first'],14840);r=reference(samples)
    return {f'{a}-{b}':measure(e,c,r,a,b,0) for a,b in ((57,76),(95,114))}


def sources(work,key):
    base=work/'digital-results'/key
    row=read(base/'seal.json')['speech'][0]
    first=row['first_native_tick']*20+row['first_slot']
    e,c=fields(find_projection(base),first,row['samples']//640)
    rate,wav=wavfile.read(work/'recordings/offline-am'/key/'upper.wav')
    assert rate==12000
    return e,c,reference(wav),first


def nominate(e,c,r):
    options=[]
    for lag in range(-600,601):
        val,n=fit(e,c,r,12,51,lag)
        halves=[fit(e,c,r,a,b,lag)[1] for a,b in ((12,31),(31,51))]
        if n>=150 and min(halves)>=30:
            options.append((val,-abs(lag),-lag,lag))
    if not options:return None
    best=max(options)
    return {'lag':best[3],'r':best[0],'candidates':len(options)}


if __name__=='__main__':
    assert digest(HERE/'protocol.md')==PIN
    # Avoid name collisions with the earlier project's evaluate.py.
    work=Path(sys.argv[1])
    if sys.argv[2]=='positive':
        score=positive()
        save(HERE/'positive.json',dict(protocol=PIN,code=digest(Path(__file__)),panels=score,passed=all(v['passed'] for v in score.values())))
        print(score)
    else:
        pos=read(HERE/'positive.json')
        assert pos['protocol']==PIN
        result=dict(positive_sha256=digest(HERE/'positive.json'),passed_positive=pos['passed'],protocol=PIN,code=digest(Path(__file__)))
        if pos['passed']:
            first=sources(work,'7l4iou');second=sources(work,'7l4iou-part02')
            o=second[3]-first[3]-15000
            x=nominate(*first[:3]);y=nominate(*second[:3])
            result.update(origins=[first[3],second[3]],first_nomination=x,second_nomination=y)
            if x is not None and y is not None:
                result['independent_clock_difference_s']=abs(x['lag']-(y['lag']-o))/50
                result['agree_within_100ms']=result['independent_clock_difference_s']<=.1
                result['first_tested_at_second_clock']={f'{a}-{b}':measure(*first[:3],a,b,y['lag']-o) for a,b in HELD}
                result['second_tested_at_first_clock']={f'{a}-{b}':measure(*second[:3],a,b,x['lag']+o) for a,b in HELD2}
        save(HERE/'results.json',result)
        print('Positive gate',pos['passed'],result.get('independent_clock_difference_s'))
