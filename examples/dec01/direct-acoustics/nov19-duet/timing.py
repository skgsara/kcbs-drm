"""Estimate one unknown native-word offset, then test independently fixed interior intervals."""
import argparse
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import correlate, resample_poly
from scipy.signal.windows import hann
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work/dec02-spectrum'
PROTOCOL = '4cea854e06cecb9de4422f0e390d7ca45813789e6a4ae027e72d39c329e4a8de'
FRAMES = 1620
HOP = 640
REGIONS = ((50,500),(650,1050),(1150,1550))
MINIMUM = 100
MP3 = {
    'duet': ('longing-is-my-happiness.mp3','75df792989414ef83c473c39894dd878194af8659cf8e9f8703cb7143080b2d4'),
    'wrong_performance': ('mothers-voice.mp3','f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc'),
}


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError('unexpected checksum for '+str(path))
    return path


def descriptor(pcm32k_float_normalized, observed_bool_N=None):
    x = np.asarray(pcm32k_float_normalized, dtype=np.float64)
    if x.ndim != 1 or len(x)%HOP or not np.isfinite(x).all():
        raise ValueError('use a complete mono normalized 32 kHz frame grid')
    frames = x.reshape(-1,HOP)
    available = np.ones(len(frames),bool) if observed_bool_N is None else np.asarray(observed_bool_N)
    if available.dtype != bool or available.shape != (len(frames),):
        raise ValueError('coverage differs from source clock')
    window = hann(HOP,sym=False)
    mag = abs(np.fft.rfft(frames*window))**2
    hz = np.fft.rfftfreq(HOP,1/32000)
    edges = (100,300,900,2400,6000)
    # Parseval with the one-sided spectrum, normalized by the window's RMS.
    scale = 2/(HOP*np.dot(window,window))
    logs = np.column_stack([np.log(np.maximum(1e-5,np.sqrt(scale*mag[:,(hz>=lo)&(hz<hi)].sum(axis=1))))
                            for lo,hi in zip(edges[:-1],edges[1:],strict=True)])
    flux = np.zeros_like(logs)
    flux[3:] = np.maximum(0,logs[3:]-(logs[2:-1]+logs[1:-2]+logs[:-3])/3)
    active = np.mean(frames**2,axis=1)>1e-6
    valid = active & available
    valid[:3] = False
    valid[3:] &= available[2:-1] & available[1:-2] & available[:-3]
    return flux, valid


def scan(rx, ref, origin, bounds):
    """Masked Pearson statistics for every proposed integer origin via linear cross-correlation."""
    x, xvalid = rx
    a,b = bounds
    y, yvalid = ref[0][a:b], ref[1][a:b]
    ix = origin + a + len(y)-1
    valid_lag = (ix>=0)&(ix<len(x)+len(y)-1)
    def cross(left, right):
        values = np.zeros(len(ix))
        product = correlate(left,right,method='fft')
        values[valid_lag] = product[ix[valid_lag]]
        return values
    xm, ym = xvalid.astype(float), yvalid.astype(float)
    count = np.maximum(0,np.rint(cross(xm,ym))).astype(int)
    n = np.maximum(1,count)
    score = np.zeros(len(ix))
    for band in range(x.shape[1]):
        xx, yy = x[:,band]*xm, y[:,band]*ym
        sx,sy = cross(xx,ym),cross(xm,yy)
        sxx,syy = cross(xx*xx,ym),cross(xm,yy*yy)
        vx,vy = np.maximum(0,sxx-sx*sx/n),np.maximum(0,syy-sy*sy/n)
        denom = np.sqrt(vx*vy)
        usable = (vx>1e-10*np.maximum(1,sxx)) & (vy>1e-10*np.maximum(1,syy))
        covariance = cross(xx,yy)-sx*sy/n
        score += np.divide(covariance,denom,out=np.zeros(len(ix)),where=usable)
    score = np.clip(score/x.shape[1],-1,1)
    score[count<MINIMUM] = np.nan
    return score,count


def locate(rx, ref, origins=None):
    if len(ref[0]) != FRAMES or len(ref[1]) != FRAMES:
        raise ValueError('historical or control reference must have exactly 1620 words')
    origins = np.arange(-FRAMES+1,len(rx[0])) if origins is None else np.unique(np.asarray(origins,dtype=int))
    scans = [scan(rx,ref,origins,b) for b in REGIONS]
    fits = scans[0][0]
    eligible = np.flatnonzero(np.isfinite(fits))
    if not len(eligible):
        return dict(origin=None, scores=[None]*3, counts=[0]*3, eligible_fit_origins=0,
                    maximum_fit_coverage=int(scans[0][1].max(initial=0)), alternative_percentile=[None]*3,
                    runner_up=None)
    best = eligible[np.argmax(fits[eligible])]
    origin = int(origins[best])
    far = np.abs(origins-origin)>50
    alternatives = []
    for scores,_ in scans:
        valid = far & np.isfinite(scores)
        alternatives.append(float(np.percentile(scores[valid],95)) if valid.any() else None)
    runners = np.flatnonzero(far & np.isfinite(fits))
    runner = None
    if len(runners):
        i = runners[np.argmax(fits[runners])]
        runner = dict(origin=int(origins[i]), score=float(fits[i]), count=int(scans[0][1][i]))
    return dict(origin=origin, scores=[float(s[best]) if np.isfinite(s[best]) else None for s,c in scans],
                counts=[int(c[best]) for s,c in scans], eligible_fit_origins=int(len(eligible)),
                maximum_fit_coverage=int(scans[0][1].max()), alternative_percentile=alternatives, runner_up=runner)


def local_correlation(x,y,mask):
    if mask.sum()<MINIMUM:
        return None
    a,b=x[mask],y[mask]
    a=a-a.mean(axis=0)
    b=b-b.mean(axis=0)
    denom=np.sqrt(np.sum(a*a,axis=0)*np.sum(b*b,axis=0))
    corr=np.divide(np.sum(a*b,axis=0),denom,out=np.zeros_like(denom),where=denom>1e-10)
    return float(np.mean(corr))


def permutation_test(rx, ref, result, i):
    origin,measured=result['origin'],result['scores'][i]
    if origin is None or measured is None:
        return dict(valid_draws=0,p_value=None,pass_gate=False)
    a,b=REGIONS[i]
    rng = np.random.default_rng([20261202,170940,a//50])
    times=origin+np.arange(a,b)
    inside=(times>=0)&(times<len(rx[1]))
    indices=times.clip(0,len(rx[1])-1)
    x=rx[0][indices]
    available=inside & rx[1][indices]
    y,mask=ref[0][a:b],ref[1][a:b]
    original=local_correlation(x,y,available&mask)
    if original is None or abs(original-measured)>1e-7:
        raise ValueError('direct masked correlation differs from search scan')
    blocks=np.arange(b-a).reshape(-1,50)
    scores=[]
    for _ in range(999):
        order=blocks[rng.permutation(len(blocks))].ravel()
        scores.append(local_correlation(x,y[order],available&mask[order]))
    count=sum(v is None or v>=measured-1e-12 for v in scores)
    p=(1+count)/1000
    q=result['alternative_percentile'][i]
    return dict(valid_draws=sum(v is not None for v in scores),p_value=p,
                pass_gate=(q is not None and measured>.08 and measured>q and p<=.025))


def receive_record(folder):
    base=folder/'receiver/estimated-music'
    report=json.loads((base/'report.json').read_bytes())
    row,=report['files']
    path=checked(base/row['file'],row['sha256'])
    wave,rate=sf.read(path)
    n=row['timeline_slots']
    if rate!=32000 or wave.shape!=(n*HOP,):
        raise ValueError('different receiver sample grid')
    mask=np.zeros(n,bool)
    for a,b in row['received_ranges']:
        if not 0<=a<b<=n or mask[a:b].any():
            raise ValueError('invalid coverage ranges')
        mask[a:b]=True
    if mask.sum()!=report['received_slots'] or np.any(wave.reshape(-1,HOP)[~mask]):
        raise ValueError('wrong reported missing-word audio')
    return descriptor(wave,mask), dict(wav_sha256=row['sha256'],report_sha256=digest(base/'report.json'),
                    native_start_word=row['first_native_tick']*20+row['first_slot'],
                    timeline_slots=n,received=int(mask.sum()),received_ranges=row['received_ranges'])


def historical(key):
    name,checksum=MP3[key]
    path=checked(ROOT/'examples/nov19'/name,checksum)
    wave,rate=sf.read(path,always_2d=True)
    div=gcd(rate,32000)
    resampled=resample_poly(wave.mean(axis=1),32000//div,rate//div)
    if len(resampled)<FRAMES*HOP:
        raise ValueError('incomplete historical MP3')
    return descriptor(resampled[:FRAMES*HOP]), dict(sha256=checksum,native_rate=rate,
             decoded_samples=len(wave),resampled_samples=len(resampled),score_samples=FRAMES*HOP)


def run(controls):
    checked(HERE/'protocol.md',PROTOCOL)
    control=json.loads(controls.read_bytes())
    if control['protocol_sha256'] != PROTOCOL or not control['controls_passed']:
        raise ValueError('registered donor qualification has not passed')
    a,a_info=receive_record(WORK/'nov19-duet')
    b,b_info=receive_record(WORK/'nov19-170052')
    ref,r_info=historical('duet')
    wrong,w_info=historical('wrong_performance')
    results={}
    for name,rx,target,meta in [('duet',a,ref,a_info),('wrong_performance',a,wrong,a_info),('wrong_recording',b,ref,b_info)]:
        row=locate(rx,target)
        row['block_permutations']=[permutation_test(rx,target,row,i) for i in (1,2)]
        row['heldout_pass']=all(s['pass_gate'] for s in row['block_permutations'])
        row['heldout_coverage_qualified']=all(x is not None for x in row['scores'][1:])
        if row['origin'] is not None:
            native=meta['native_start_word']+row['origin']
            row['reference_word0_native_tick_slot'] = list(divmod(native,20))
        results[name]=row
    return dict(protocol_sha256=PROTOCOL,implementation_sha256=digest(Path(__file__)),controls_sha256=digest(controls),
              receivers={'duet':a_info,'wrong_recording':b_info},references={'duet':r_info,'wrong_performance':w_info},
              strips_seconds=[[a//50,b//50] for a,b in REGIONS],comparisons=results,
              timing_supported=(results['duet']['heldout_pass'] and not results['wrong_recording']['heldout_pass']
                                 and not results['wrong_performance']['heldout_pass']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('controls',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=run(args.controls)
    with args.output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')
