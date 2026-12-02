"""Independently check the catalogue matcher on synthetic panels and the two frozen IQ searches."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.signal.windows import hann

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parents[5]
WORK = ROOT/'work/dec02-spectrum/music-period-trajectory/album-acoustics'
PROTOCOL = 'c380ecc6864600092ef63f16c8d54a0e0e2ca769f8b77549c184e1f5f37e80b2'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pearson(x, y):
    x = np.asarray(x, float) - np.mean(x, dtype=float)
    y = np.asarray(y, float) - np.mean(y, dtype=float)
    denominator = np.linalg.norm(x) * np.linalg.norm(y)
    return float(np.dot(x, y)/denominator) if denominator > 1e-10 else 0.


def direct(q, ref, slots, start):
    target = slice(start, start+len(slots))
    rhythm = np.mean([pearson(q['rhythm'][slots,j], ref['rhythm'][target,j]) for j in range(4)])
    keep = q['mask'][slots] & ref['mask'][target]
    votes = np.zeros(len(slots))
    if np.any(keep):
        cents = 1200*np.log2(q['hz'][slots][keep]/ref['hz'][target][keep])
        votes[keep] = np.exp(-.5*(cents/75)**2)
    pitch = votes.sum()/q['mask'].sum()
    return np.array([rhythm, pitch, (rhythm + pitch)/2])


def compare(kernel_module, count):
    rng = np.random.default_rng(8131+count)
    n = count*20
    size = n+63
    q = dict(rhythm=rng.normal(size=(n,4)), hz=rng.uniform(75,360,n), mask=rng.random(n)>.33)
    ref = dict(rhythm=rng.normal(size=(size,4)), hz=rng.uniform(55,441,size), mask=rng.random(size)>.49)
    true_start = 29
    aligned = slice(true_start,true_start+n)
    # Preserve within-window correlation while varying absolute responses and dynamic scales.
    ref['rhythm'][aligned] = q['rhythm'] * np.array([.2,3.,.5,2.]) + [-10,1,5,-3]
    ref['hz'][aligned] = q['hz'] * 2**(25/1200)
    q['hz'][~q['mask']] = 98
    ref['hz'][~ref['mask']] = 0
    # One constant reference channel in the exact window must contribute zero average correlation.
    ref['rhythm'][aligned,3] = -7.0
    kernel = kernel_module.prepare_blocks(q, ref)
    identity = np.arange(count)
    errors = []
    per_mode = {}
    orders = {'true':identity, 'shuffle':rng.permutation(count), 'displaced':np.roll(identity, 5)}
    for kind, order in orders.items():
        array = np.asarray(kernel_module.window_scores(kernel, order))
        slots = np.concatenate([np.arange(start*20, (start+1)*20) for start in order])
        expected = np.stack([direct(q, ref, slots, start) for start in range(1+size-n)])
        assert array.shape == expected.shape, (array.shape, expected.shape)
        err = np.max(abs(array-expected), axis=0)
        errors.append(err)
        assert np.max(err)<3e-5,(kind, count, err)
        per_mode[kind] = dict(max_error_by_column=err.tolist(), tested_origins=len(array))
        if kind=='true':
            hand_vote = (q['mask'] & ref['mask'][aligned]).sum()/q['mask'].sum()*np.exp(-.5*(25/75)**2)
            np.testing.assert_allclose(array[true_start,:2], [.75, hand_vote], rtol=0, atol=3e-5)
    return dict(words=n, blocks=count, spans_per_order=1+size-n, planted_start_word=true_start,
                planted_rhythm=.75, expected_planted_pitch=float(hand_vote),
                supported_query=int(q['mask'].sum()), common_reliable=int((q['mask'] & ref['mask'][aligned]).sum()),
                orders=per_mode, worst_absolute_error=float(np.max(errors)))


def band_reference(x):
    # At row i the 60-ms analysis window is centred on word i at 10+20*i ms.
    n = len(x)//256
    taper = hann(768,sym=False)
    freq = np.fft.rfftfreq(768,1/12800)
    out = []
    for i in range(n):
        pos = np.arange((i-1)*256,(i+2)*256)
        signal = np.zeros(768)
        valid = (pos>=0)&(pos<len(x))
        signal[valid] = x[pos[valid]]
        # Positive-frequency mean square including the one-sided doubling.
        power = 2*abs(np.fft.rfft(signal*taper))**2/(768*np.sum(taper*taper))
        out.append([np.log(max(1e-12, power[(freq>=lo)&(freq<hi)].sum())) for lo,hi in ((80,300),(300,1500),(1500,5000))])
    out = np.array(out)
    ext = np.pad(out,((1,1),(0,0)),mode='edge')
    return .25*(ext[:-2]+2*ext[1:-1]+ext[2:])


def temporal_origin(module):
    n = 80
    t = np.arange(n*256)/12800
    # Asymmetric broadband transitions at known physical coordinates; distinct phase in each frequency region.
    rng = np.random.default_rng(8911)
    signals = [np.sin(2*np.pi*hz*t + phase)*np.repeat(rng.uniform(.03,.22,n),256)
               for hz,phase in [(175,.6),(750,.2),(3000,1.4)]]
    x = sum(signals)
    actual = module.rhythm(x)
    golden = band_reference(x)
    assert actual.shape==(n,4), actual.shape
    # Normalization of the spectrum may add a frequency-independent constant. Centring cancels it in Pearson correlations.
    delta = actual[:,:3]-golden
    centered = delta - delta.mean(axis=0)
    error = np.max(abs(centered))
    assert error < 5e-5, error
    attack = np.mean(np.maximum(golden - golden[np.maximum(np.arange(n)-3,0)],0),axis=1)
    np.testing.assert_allclose(actual[:,3],attack,atol=1e-12)
    # In the original period convention, the first/last word lack a full 60-ms analysis window.
    period, mask = module.catalogue_periods(x)
    for k in (0,1,7,62,n-2,n-1):
        if k in (0,n-1):
            assert not mask[k] and period[k]==0
            continue
        w = x[(k-1)*256:(k+2)*256]
        z = w-w.mean()
        lags = np.arange(29,232)
        normalized = [np.dot(z[:-lag],z[lag:])/(np.linalg.norm(z[:-lag])*np.linalg.norm(z[lag:])) for lag in lags]
        assert period[k] == 12800/lags[np.argmax(normalized)]
    return dict(frames=n, centres_ms=[10,30,50], centred_log_band_max_abs_error=float(error),
                absolute_log_band_offsets=delta.mean(axis=0).tolist())



def numeric_arrays(record,p):
    assert digest(p)==record['sha256']
    with np.load(p,allow_pickle=False) as v:
        return {k:v[k] for k in ('rhythm','hz','mask')}


def direct_all(q,ref):
    # Compute each reference-window Pearson denominator explicitly instead of using prefix sums.
    n = len(q['hz'])
    x = q['rhythm'] - q['rhythm'].mean(axis=0)
    qnorm = np.sqrt(np.sum(x*x,axis=0))
    rwin = np.lib.stride_tricks.sliding_window_view(ref['rhythm'],n,axis=0).transpose(0,2,1)
    fwin = np.lib.stride_tricks.sliding_window_view(ref['hz'],n)
    maskwin = np.lib.stride_tricks.sliding_window_view(ref['mask'],n)
    out = np.empty((len(rwin),3))
    valid=q['mask'];qfreq=q['hz'][valid]
    for lo in range(0,len(rwin),128):
        idx=slice(lo,lo+128)
        y = rwin[idx] - rwin[idx].mean(axis=1,keepdims=True)
        den = np.sqrt(np.sum(y*y,axis=1)) * qnorm
        r = np.divide(np.einsum('nwc,wc->nc',y,x),den,out=np.zeros_like(den),where=den>1e-10).mean(axis=1)
        cents=1200*np.log2(qfreq/np.maximum(fwin[idx][:,valid],1))
        pitch=(np.exp(-.5*(cents/75)**2)*maskwin[idx][:,valid]).mean(axis=1)
        out[idx]=np.column_stack((r,pitch,(r+pitch)/2))
    return out


def actual(mod):
    work=WORK
    published=json.loads((work/'result.json').read_bytes())
    assert published['scorer_sha256']==digest(STUDY/'score.py')
    f=json.loads((work/'features.json').read_bytes())
    qmeta=json.loads((work/'queries.json').read_bytes())
    result={}
    for i,name in enumerate(('primary','disjoint')):
        qr=qmeta['queries']['3205-'+name]
        q=numeric_arrays(qr,work/qr['file'])
        m=published['queries'][name]['metrics']
        orders=mod.permutations(len(q['hz']),2026120391+i)
        blocks=len(q['hz'])//20
        rng=np.random.default_rng(2026120391+i)
        chosen=[np.arange(blocks)]
        while len(chosen)<100:
            indices=rng.permutation(blocks)
            if not np.array_equal(indices,chosen[0]):chosen.append(indices)
        chosen.append(np.roll(chosen[0],5))
        np.testing.assert_array_equal(orders,chosen)
        maxima=[]
        peak_error=0
        for tr in f['tracks']:
            ref=numeric_arrays(tr,work/'features'/tr['file'])
            track_scores=[]
            for j in (0,38):
                slots=(20*chosen[j][:,None]+np.arange(20)).reshape(-1)
                values=direct_all({k:v[slots] for k,v in q.items()},ref)
                origins=np.argmax(values,axis=0)
                track_scores.append(values[origins,np.arange(3)])
                if tr['track']==m['combined']['winning_track'] and j==0:
                    start=round(m['combined']['start_seconds']*50)
                    assert start==origins[2]
                    one=direct(q,ref,slots,start)
                    np.testing.assert_allclose(one[2],m['combined']['score'],atol=1e-10,rtol=0)
                    result[name]=dict(track=tr['track'],start_word=start,direct_at_combined_peak=one.tolist(),matched_all_random_orders=True)
            maxima.append(track_scores)
        maxval=np.max(maxima,axis=0)
        for j,c in enumerate(('rhythm','pitch','combined')):
            peak_error=max(peak_error,abs(maxval[0,j]-m[c]['score']),abs(maxval[1,j]-m[c]['full_catalogue_null_maxima'][37]))
        assert peak_error<1e-9,peak_error
        result[name].update(catalogue_origins=published['queries'][name]['number_of_origins'],permutation_38_max=maxval[1].tolist(),maximum_error=float(peak_error))
    return dict(results_sha256=digest(work/'result.json'),queries=result)

def main():
    assert digest(STUDY/'protocol.md')==PROTOCOL
    spec=importlib.util.spec_from_file_location('synthetic_catalogue_matcher', STUDY/'score.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    result=dict(protocol_sha256=PROTOCOL, matcher_sha256=digest(STUDY/'score.py'), script_sha256=digest(Path(__file__)),
                window_tests=[compare(mod,30),compare(mod,25)],features=temporal_origin(mod), actual=actual(mod))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))

if __name__=='__main__':
    main()
