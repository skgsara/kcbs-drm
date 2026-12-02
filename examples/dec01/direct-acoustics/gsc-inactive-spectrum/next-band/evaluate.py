"""Score the frozen band-six constraints against passive stock traces and fixed-time AM."""
import json

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly
import soundfile as sf

from fields import Reader, PROTOCOL, summarize
from stock import HERE, OUT, KNOWN, authored_words, trace_vectors, digest

AM_DIGEST = 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'


def check_authored(reader, name):
    w, m, trace = authored_words(name)
    f, ranks = reader.extract(w,m)
    by_frame = {n:i for i,n in enumerate(f['row'])}
    count = 0
    native = []
    for n,k,rank,sgn,vec in trace_vectors(trace):
        i = by_frame[n]
        assert k==f['k'][i] and rank in ranks[i]
        np.testing.assert_array_equal(vec,reader.tables[k][sgn,rank])
        np.testing.assert_array_equal(vec[~f['possible'][i]],0)
        assert (vec[f['required'][i]] != 0).all()
        lo,hi = f['occupied_interval'][i]
        assert abs(vec[lo:hi]).sum() > 0
        a = f['affine_unit'][i]
        assert abs((vec/np.linalg.norm(vec)-a)@a) < 1e-6
        native.append(n)
        count += 1
    np.testing.assert_array_equal(native,f['row'])
    for line in trace.open():
        if line.startswith('M '):
            t = line.split()
            n = int(t[1])
            if n not in by_frame:
                continue
            i = by_frame[n]
            mapped = np.array([float.fromhex(x) for x in t[2+96:2+112]])
            assert np.linalg.norm(mapped)>0 and (mapped[~f['possible'][i]]==0).all()
            lo,hi = f['occupied_interval'][i]
            assert abs(mapped[lo:hi]).sum()>0
    return dict(passive_vectors_checked=count, **summarize(f))


def observations(wave,starts):
    band = dct(wave[starts[:,None]+np.arange(256)],type=4,norm='ortho',axis=1)[:,96:112]
    squared = band**2
    power = squared.sum(axis=1,keepdims=True)
    normalized = np.divide(squared,power,out=np.zeros_like(squared),where=power>0)
    return normalized, power[:,0]>0


def excess(q, obs, valid):
    return float((q[valid]*obs[valid]).sum(axis=1).mean()-1/16) if valid.any() else None


def permutations(q, reference, k):
    scores = np.zeros(1)
    for pulses in np.unique(k):
        use = k == pulses
        model, target = q[use], reference[use]
        model = model-model.mean(axis=0)
        target = target-target.mean(axis=0)
        scores_k = np.array([(np.roll(model,i,axis=0)*target).sum()/len(k) for i in range(len(model))])
        scores = (scores[:,None]+scores_k).ravel()
    n = int((scores>=scores[0]-1e-14).sum())
    return dict(matched=float(scores[0]), count=len(scores), at_least_matched=n,
                tail_fraction=n/len(scores), passes=bool(scores[0]>0 and n/len(scores)<=.05))


def am_window(f, native, y, a, b):
    qualified = (np.ptp(f['profile'],axis=1)>1e-7) & (native>=a*50) & (native<b*50)
    q, k = f['profile'][qualified],f['k'][qualified]
    known = f['possible'][qualified]
    times = native[qualified]*256 - round(5.26*12800) - 326
    r, nonzero = observations(y,times)
    late, late_ok = observations(y,times+64000)
    count = (~known).sum(axis=1)
    use = (count>0) & nonzero
    missing = float(((r[use]*(~known[use])).sum(axis=1)/count[use]).mean()) if use.any() else None
    available = float(((r[use]*known[use]).sum(axis=1)/(16-count[use])).mean()) if use.any() else None
    return dict(words=len(k), by_pulse_count={str(p):int((k==p).sum()) for p in np.unique(k)},
                nonzero_reference=int(nonzero.sum()), matched_excess=excess(q,r,nonzero),
                half_excess=excess(np.roll(q,len(q)//2,axis=0),r,nonzero), five_seconds_late_excess=excess(q,late,late_ok),
                centered_layout_permutations=permutations(q[nonzero],r[nonzero],k[nonzero]),
                excluded_words=int(use.sum()), mean_energy_in_excluded_bin=missing, mean_energy_in_possible_bin=available,
                shared_signed_words=int(f['shared_pulses'][qualified].any(axis=1).sum()))


def main():
    seal = json.loads((HERE/'sealed.json').read_bytes())
    assert digest(HERE/'protocol.md')==seal['protocol_sha256']==PROTOCOL
    assert digest(HERE/'fields.py')==seal['reader_sha256'] and digest(HERE/'range/ranks.py')==seal['candidate_sha256']
    reader = Reader()
    assert digest(OUT/'stock.i8')==seal['tables_sha256']
    authored = {n:check_authored(reader,n) for n in KNOWN}
    src = OUT/'nov28-cf32.npz'
    meta = seal['sources']['nov28-cf32']
    assert digest(src)==meta['output_sha256']
    am = OUT.parent.parent/'simulcast-validation/comparison/6100.wav'
    assert digest(am)==AM_DIGEST
    y, fs = sf.read(am)
    assert fs==12000 and y.ndim==1
    y = resample_poly(y,16,15)
    with np.load(src) as f:
        local = f['native']-meta['native_origin']
        windows = {f'{a}-{b}':am_window(f,local,y,a,b) for a,b in ((57,76),(95,114))}
    result = dict(seal_sha256=digest(HERE/'sealed.json'), scorer_sha256=digest(HERE/'evaluate.py'),
                  independent_am_sha256=AM_DIGEST,stock=authored,windows=windows,
                  both_registered_windows_pass=all(w['centered_layout_permutations']['passes'] for w in windows.values()))
    (HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
