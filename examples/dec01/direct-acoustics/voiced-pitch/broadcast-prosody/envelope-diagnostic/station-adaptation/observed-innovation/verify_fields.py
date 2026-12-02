"""Check complete native tracks against the instrumented independent 3GPP decoder."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly

from field_features import BANDS, FEATURE_NAMES, ROOT, halfword_features, observed_tracks

HERE = Path(__file__).resolve().parent
DIRECT = ROOT / 'examples/dec01/direct-acoustics'
TRACES = ROOT / 'work/dec01-iq/pulse-ablation'
sys.path.insert(0, str(DIRECT/'partial-tracks'))
from stock import read_input


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def scalar_features(p, known, y):
    # Scalar check uses an explicit Fourier sum independent of the FFT and
    # negative-frequency symmetry used in the production feature function.
    p = p.astype(np.float64)
    weight = y * known
    def dot(a, b):
        norm = np.linalg.norm(a)*np.linalg.norm(b)
        return float(np.dot(a, b)/norm) if norm else 0.
    power = p@p
    output = [power, (p[:64]@p[:64])/power if power else 0.,
              dot(p, weight), dot(p[:64], weight[:64]), dot(p[64:], weight[64:])]
    transform = np.exp(-2j*np.pi*np.outer(np.arange(128), np.arange(128))/128)
    x, z = transform@p, transform@y
    total = float(np.vdot(x, x).real)
    coherence = []
    for lo, hi in BANDS:
        a, b = x[lo//100:hi//100], z[lo//100:hi//100]
        den = np.linalg.norm(a) * np.linalg.norm(b)
        output.append(2*np.vdot(a,a).real/total if total else 0.)
        coherence.append(np.vdot(a,b).real/den if den else 0.)
    return np.array(output+coherence)


def controls(direct, known, carrier):
    # The first 256 consecutive open words are enough to check both arms,
    # rows inside FIR support, physically missing selectors and poisoned bits.
    w, m, c = direct[:256], known[:256], carrier[:256*640]
    m = m.copy()
    m[::17] = False
    m[::13, 10:] = False
    poison = np.where(m,w,np.uint8(255))
    pp, tracks = observed_tracks(w,m)
    variants = [halfword_features(w,m,c,shuffled=flag) for flag in (False,True)]
    q, qt = observed_tracks(w,m,shuffled=True)
    assert np.array_equal(qt,tracks)
    before = np.sort(np.abs(pp.reshape(-1,4,16,4)), axis=2)
    after = np.sort(np.abs(q.reshape(-1,4,16,4)), axis=2)
    assert np.array_equal(before, after) and np.count_nonzero(pp!=q)>0
    assert np.array_equal(observed_tracks(w[::-1],m[::-1],shuffled=True)[0],q[::-1])
    expected_layout = np.sum(tracks.reshape(-1,8) * (1 << np.arange(8)), axis=1)
    expected_mode = np.repeat(np.where(m[:,0], w[:,0].astype(int)&252, -1), 2)
    expected_groups = list(zip(expected_mode.tolist(), (np.arange(len(w)*2)%2).tolist(), expected_layout.tolist()))
    for idx, arm in enumerate(variants):
        doubled = halfword_features(poison,m,c,shuffled=bool(idx))
        assert all(np.array_equal(value, doubled[key]) for key, value in arm.items())
        assert np.array_equal(arm['layout'], expected_layout) and np.array_equal(arm['mode'], expected_mode)
        assert len(set(zip(expected_groups, arm['group'].tolist()))) == len(set(expected_groups)) == len(set(arm['group']))
        assert np.array_equal(arm['support'],expected_layout!=0) and not arm['features'][~arm['support']].any()
        assert np.array_equal(arm['coverage'],tracks.reshape(-1,8).sum(axis=1))
    assert all(np.array_equal(variants[0][key],variants[1][key]) for key in variants[0] if key!='features')
    core = resample_poly(c.astype(np.float32), 2, 5).reshape(-1,128)
    seen = np.tile(tracks,(1,1,16)).reshape(-1,128)
    sel = np.flatnonzero(variants[0]['support'])[::16]
    largest = 0.
    for packs,arm in zip((pp,q),variants):
        for i in sel:
            product = scalar_features(packs.reshape(-1,128)[i], seen[i], core[i].astype(np.float64))
            diff = np.max(np.abs(product - arm['features'][i]))
            largest = max(largest,diff)
    assert largest<2e-6
    assert np.all(np.isfinite(variants[0]['features'])) and np.all(np.isfinite(variants[1]['features']))
    return dict(words=len(w), drawn_scalar_rows_both_arms=2*len(sel), max_scalar_feature_absolute_error=largest,
                changed_halfwords=int(np.any(variants[0]['features']!=variants[1]['features'],axis=1).sum()),
                supported_halfwords=int(variants[0]['support'].sum()))


def verify():
    pins = DIRECT / 'partial-tracks/stock.json'
    alias = DIRECT / 'partial-tracks/alias-stock.json'
    assert digest(pins)=='0cf9f1b14b0e6c0a23668359997d4f79be6555ab095eed00d7377f4179006591'
    assert digest(alias)=='56d314bedcc629f6f74973ea79a1769e33fe96f855517c462ff90d1e15ffbc65'
    old = json.loads((DIRECT/'pulse-ablation/result.json').read_bytes())['sources']
    sources = []
    for record, prior in zip(json.loads(pins.read_bytes())['sources'],old,strict=True):
        name = record['source']
        assert name==prior['source']
        trace = TRACES/name
        assert digest(trace/'oracle-vector.bin')==record['oracle_vector_sha256']
        w,m,frames,subs,oracle = read_input(TRACES/'inputs'/name, trace, prior)
        pulses, tracks = observed_tracks(w,m)
        known = np.tile(tracks[frames,subs], (1,16))
        actual = pulses[frames,subs]
        assert int(known.sum())==record['counts']['baseline_known']
        assert np.array_equal(actual[known], oracle[known]) and not np.any(actual[~known])
        assert tracks[(w[:,0] & 252) == 0x50].any()
        carrier = np.fromfile(trace/'stock.pcm',dtype='<i2')
        assert len(carrier)==640*len(w)
        sources.append(dict(source=name, stream=prior['stream_sha256'], oracle=record['oracle_vector_sha256'],
                            eligible_words=len(frames)//4, exact_tracks=int(known.sum())//16,
                            exact_samples=int(known.sum()), nonzero_exact_samples=int(np.count_nonzero(actual[known])),
                            sample_mismatches=0, stress=controls(w,m,carrier)))
    alias_stats = json.loads(alias.read_bytes())['variants']
    return dict(feature_source=digest(HERE/'field_features.py'), stock_receipt=digest(pins),
                prior_unsharpened_stock_receipt=digest(alias),
                prior_unsharpened_exact_samples={k:v['direct']['counts']['baseline_known'] for k,v in alias_stats.items()},
                prior_unsharpened_model='Both stock fixtures share pulse payloads.', features=list(FEATURE_NAMES), sources=sources)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    output = verify()
    with args.output.open('x') as f:
        json.dump(output,f,indent=2,allow_nan=False)
        f.write('\n')
