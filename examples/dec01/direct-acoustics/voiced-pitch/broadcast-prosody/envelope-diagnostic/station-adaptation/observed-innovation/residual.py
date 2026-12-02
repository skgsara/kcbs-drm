"""Test the incremental band-level correction from the received innovation."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf

from source import HERE, STATION, WORK, PIN, adjusted, cases, digest, rawhash, read, save
from prepare import EST, ROOT
from freeze_station import native
from estimate import design, levels, observation, powers, waveform
from field_features import FEATURE_NAMES, halfword_features

TARGETS = 12
RIDGE = .1
MODES = ('received', 'rotated', 'shuffled')


def audio(path, expected):
    signal, rate = sf.read(path, dtype='int16')
    assert rate == 32000 and signal.ndim == 1 and rawhash(signal) == expected
    return signal


def archive(row, *, target=False):
    folder = WORK / row['pcm']
    proof = read(folder / 'meta.json')
    assert proof['source'] == row['pcm'] and digest(folder / 'direct.npz') == proof['masked']
    carrier = audio(folder / 'carrier.flac', proof['receiver'])
    with TemporaryDirectory(dir=WORK) as scratch:
        path = Path(scratch) / 'carrier.wav'; wavfile.write(path, 32000, carrier)
        x, active, _, _, _ = design(path, folder / 'direct.npz', 0)
    base = audio(folder / 'station.flac', proof['station'])
    out = context(x, active, base, folder / 'direct.npz', 0)
    if target:
        stock = audio(folder / 'stock.flac', proof['stock'])
        out['y'] = np.clip(levels(powers(stock))[:, :TARGETS] - out['station_levels'][:, :TARGETS], -18., 18.)
    return out


def broadcast(name):
    x, active, pitch, wave = native(name)
    base, _ = adjusted(x, active, pitch, wave, 'received')
    published = read(STATION / 'held.json')['files'][name]['arms']['received']['pcm']
    assert rawhash(base) == published
    row = read(EST / 'forecasts.json')['files'][name]
    direct = ROOT / row['direct']['path']
    assert digest(direct) == row['direct']['sha256']
    return context(x, active, base, direct, row['first'])


def context(native_features, active, base, direct, first):
    station_levels = levels(powers(base))
    n = len(base) // 640
    words, mask, _ = observation(direct, first, n)
    out = halfword_features(words, mask, base)
    wrong = halfword_features(words, mask, base, shuffled=True)
    for key in ('support','mode','layout','group','coverage'):
        np.testing.assert_array_equal(out[key], wrong[key])
    support = active[:-1] & out['support']
    idx = np.flatnonzero(support)
    true = out['features'][idx]
    assert np.isfinite(true).all() and np.isfinite(wrong['features'][idx]).all()
    moved = true.copy()
    group = out['group'][idx]
    for g in np.unique(group):
        pick = np.flatnonzero(group == g)
        moved[pick] = np.roll(true[pick], len(pick) // 2, axis=0)
    nuisance = np.column_stack((native_features[idx], station_levels[idx], np.gradient(station_levels,axis=0)[idx]))
    coverage = dict(hops=len(support), active_hops=int(active[:-1].sum()), supported_hops=len(idx),
                    physical_tracks=int(out['coverage'][idx].sum()), classes=len(np.unique(group)),
                    moved=int(np.any(true!=moved,axis=1).sum()),
                    shuffled=int(np.any(true!=wrong['features'][idx],axis=1).sum()))
    return dict(base=base, active=active, idx=idx, station_levels=station_levels,
                nuisance=nuisance, received=true, rotated=moved, shuffled=wrong['features'][idx], coverage=coverage)


def standardize(x, w):
    mean = w @ x
    center = x-mean
    scale = np.sqrt(w @ (center*center))
    keep = np.flatnonzero(scale >= .0001)
    return mean[keep], scale[keep], keep


def project(x, mean, scale, keep):
    return np.clip((x[:,keep]-mean)/scale,-8.,8.)


def ridge(x, y, w):
    wx = x.T * w
    gram = wx @ x
    gram.flat[::len(gram)+1] += RIDGE
    return np.linalg.solve(gram, wx @ y)


def train():
    training, _, _ = cases()
    records = []
    count = {}
    for row in training:
        rec = archive(row, target=True)
        idx = rec['idx']; count[row['pcm']] = rec['coverage']
        assert len(idx) > 0
        records.append((rec['nuisance'], rec['received'], rec['y'][idx], np.full(len(idx), 1./(len(training)*len(idx)))))
    x, f, y, w = (np.concatenate([r[i] for r in records],axis=0).astype(np.float64) for i in range(4))
    np.testing.assert_allclose(w.sum(), 1.)
    xm,xs,xk = standardize(x,w)
    z = project(x,xm,xs,xk); zm = w @ z
    fy = np.column_stack((f,y)); ym = w @ fy
    coef = ridge(z-zm,fy-ym,w)
    residual = fy - ((z-zm) @ coef + ym)
    field = residual[:,:f.shape[1]]; target = residual[:,f.shape[1]:]
    fm,fs,fk = standardize(field,w)
    zf = project(field, fm, fs, fk)
    pulse_coef = ridge(zf, target, w)
    dest = HERE/'weights.npz'
    np.savez_compressed(dest,xm=xm,xs=xs,xk=xk,zm=zm,ym=ym,coef=coef,fm=fm,fs=fs,fk=fk,pulse_coef=pulse_coef)
    save(HERE/'training.json',dict(protocol=PIN,code=digest(Path(__file__)),extractor=digest(HERE/'field_features.py'),
         station_training=digest(STATION/'training.json'),weights=digest(dest),features=list(FEATURE_NAMES),
         target_count=TARGETS,ridge=RIDGE,field_columns=len(fk),nuisance_columns=len(xk),donors=count))


def model():
    receipt = read(HERE/'training.json')
    assert receipt['code']==digest(Path(__file__)) and receipt['extractor']==digest(HERE/'field_features.py')
    assert receipt['weights']==digest(HERE/'weights.npz') and receipt['protocol']==PIN
    with np.load(HERE/'weights.npz', allow_pickle=False) as z:
        return dict(z)


def predict(rec, m):
    x = project(rec['nuisance'],m['xm'],m['xs'],m['xk']) - m['zm']
    expected = x @ m['coef'] + m['ym']
    n = len(FEATURE_NAMES)
    prediction = {}
    for arm in MODES:
        remaining = rec[arm]-expected[:,:n]
        z = project(remaining,m['fm'],m['fs'],m['fk'])
        prediction[arm] = np.clip(.5*(z @ m['pulse_coef']),-3,3)
    return prediction, expected[:,n:]


def schedule_hash(db):
    import hashlib
    return hashlib.sha256(np.asarray(db,dtype='<f8').tobytes()).hexdigest()


def signed(rec, db):
    gain = np.zeros((len(rec['active']), 15))
    gain[rec['idx'],:TARGETS] = db
    wave, health = waveform(rec['base'],gain,rec['active'])
    assert health['rails']==health['filled_silent_words']==0 and health['peak']<=31456
    return wave, health


def support_test():
    _, held, _ = cases(); m = model(); sealed = {}; items = {}
    for row in held:
        rec = archive(row)
        pred, nuisance = predict(rec,m)
        key = row['pcm']
        items[key] = dict(t=row['t'], day=row['day'], role=row['role'], coverage=rec['coverage'],
                          station=rawhash(rec['base']),nuisance=schedule_hash(nuisance),
                          fields={a:schedule_hash(v) for a,v in pred.items()})
        sealed[key] = (pred,nuisance,rec['station_levels'][rec['idx'],:TARGETS],rec['idx'])
    save(HERE/'station-seal.json',dict(training=digest(HERE/'training.json'),items=items))
    rows={}
    for row in held:
        key=row['pcm']; pred,nuisance,before,idx=sealed[key]; folder=WORK/key
        stock=audio(folder/'stock.flac',read(folder/'meta.json')['stock'])
        target=np.clip(levels(powers(stock))[idx,:TARGETS]-before,-18,18)-nuisance
        assert schedule_hash(nuisance)==items[key]['nuisance']
        result={a:float(np.mean((target-p)**2)) for a,p in pred.items()}
        result['baseline']=float(np.mean(target**2))
        rows[key]=dict(day=row['day'], t=row['t'], role=row['role'], mse=result,
                       reduction={a:result['baseline']-result[a] for a in MODES})
    supported=sum(v['coverage']['supported_hops']>=100 for v in items.values())
    advantages={a:float(np.median([r['mse'][a]-r['mse']['received'] for r in rows.values()]))
                for a in ('baseline','rotated','shuffled')}
    cover={}
    for name in ('kss','fleurs','nov28'):
        rec=broadcast(name); cover[name]=rec['coverage']
    save(HERE/'support.json',dict(station_seal=digest(HERE/'station-seal.json'),case_mse=rows,
         comparison_units='squared dB on supported 10 ms hops', station_at_least_100=supported,
         paired_median_gain=advantages,held_coverage=cover,passed=supported>=5 and all(v>0 for v in advantages.values())))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('train','support'))
    assert digest(HERE/'protocol.md')==PIN
    {'train':train,'support':support_test}[parser.parse_args().stage]()
