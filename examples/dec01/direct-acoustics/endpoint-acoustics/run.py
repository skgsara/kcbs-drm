"""Cross-source prediction of LPC acoustic shape from visible endpoint categories."""
import argparse
import importlib.util
import json
import os
from pathlib import Path

for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[env] = '1'

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('midpoint_study',HERE.parent/'lsf-speech-check/evaluate.py')
midpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(midpoint)
prior, lpc, neural, ridge = midpoint.prior, midpoint.lpc, midpoint.neural, midpoint.previous


def categories(words):
    """Six independently observed endpoint categories in each of three layouts."""
    mode = words[:,0]
    generic = np.isin(mode & 0xfc,(0x50,0x98))
    voiced = (mode & 0xfc) == 0x58
    safe = (mode & 2) != 0
    family = np.where(generic,0,np.where(safe,1,2))
    prefix = np.where(generic, (((words[:,5] >> 5) & 3) << 6) | (words[:,3] & 63),
                      np.where(safe,words[:,3] & 3,words[:,3] & 15))
    cols = (prefix,words[:,2] >> 4,words[:,2] & 15,words[:,3] >> 4,words[:,3] & 15,words[:,5] >> 5)
    widths = np.array((256,16,16,16,16,8))
    keys = np.column_stack(cols) + family[:,None]*widths
    keys[~(generic | voiced)] = -1
    return keys


def public_words(manifest, ordinal, pinned):
    entries = json.loads(manifest.read_bytes())['sources']
    where = np.sort(np.random.default_rng([neural.SEED,ordinal]).choice(
        pinned['frames'],pinned['selected_frames'],replace=False))
    assert lpc.digest(where,'<i8') == pinned['centers_sha256']
    result = []
    start = 0
    for entry in entries:
        count = entry['frames']
        selection = where[(where >= start) & (where < start+count)]-start
        start += count
        if len(selection):
            path = manifest.parent/entry['npz']
            assert midpoint.digest(path) == entry['sha256']
            with np.load(path,allow_pickle=False) as data:
                words = data['direct_octets'][selection]
            assert not words[:,~neural.VISIBLE].any()
            result.append(categories(words))
    return np.concatenate(result)


def donor_effect(donor_keys, residual, test_keys):
    valid = donor_keys[:,0] >= 0
    keys = donor_keys[valid]
    errors = residual[valid].copy()
    tables = [np.zeros((768,errors.shape[1])) for _ in range(keys.shape[1])]
    for _ in range(2):
        for col, table in enumerate(tables):
            groups = keys[:,col]
            errors += table[groups]
            table.fill(0)
            np.add.at(table,groups,errors)
            table /= np.bincount(groups,minlength=len(table))[:,None]+64
            errors -= table[groups]
    test_valid = test_keys[:,0] >= 0
    result = np.zeros((len(test_keys),errors.shape[1]))
    result[test_valid] = sum(table[test_keys[test_valid,col]] for col,table in enumerate(tables))
    return result


def run(output):
    previous = json.loads((ridge.HERE/'result.json').read_bytes())
    registered = json.loads((ridge.NEURAL/'neural-result.json').read_bytes())
    folds = json.loads((HERE.parent/'band-resynthesis/result.json').read_bytes())['folds']
    work = prior.ROOT/'work/dec01-iq'
    corpus = work/'speech-generalization'
    public = []
    for ordinal,(relative,lang) in enumerate((('extra/manifest.json','english'),('fleurs/training/manifest.json','korean'))):
        manifest = corpus/relative
        x,y = ridge.supplement(manifest,ordinal,registered[lang])
        public.append((x,y,public_words(manifest,ordinal,registered[lang])))
    px,py,pk = [np.concatenate(parts) for parts in zip(*public,strict=True)]
    del public
    mean, scale = px.mean(axis=0,dtype=np.float64), np.maximum(px.std(axis=0,dtype=np.float64),0.05)
    external = ridge.moments(px,py,mean,scale)
    cache = work/'issue4-acelp/run1'
    sources, feats, labels, modes = ridge.a1_sources(cache,folds)
    keys = [categories(neural.direct_words(cache/s.name/'speech.192')) for s in sources]
    stats = [ridge.moments(x,y,mean,scale) for x,y in zip(feats,labels,strict=True)]
    result = []
    for i,source in enumerate(sources):
        other = [j for j in range(len(sources)) if j!=i]
        donor_x = [px]+[feats[j] for j in other]
        donor_y = np.concatenate([py]+[labels[j] for j in other])
        donor_keys = np.concatenate([pk]+[keys[j] for j in other])
        lo,hi = donor_y.min(axis=0),donor_y.max(axis=0)
        # Same fitted coefficients for the baseline and donor-residual scoring.
        combined = np.concatenate([feats[i]]+donor_x)
        prediction = ridge.prediction([external]+[stats[j] for j in other],combined,mean,scale,lo,hi)
        base = prediction[:len(feats[i])]
        correction = donor_effect(donor_keys,donor_y-prediction[len(base):],keys[i])
        augmented = np.clip(base+correction,lo,hi)
        shuffled = correction.copy()
        for mode in np.unique(modes[i]):
            at = np.flatnonzero(modes[i] == mode)
            shuffled[at] = correction[np.random.default_rng([20261208,i,int(mode)]).permutation(at)]
        estimates = dict(base=base,endpoint=augmented,shuffle=np.clip(base+shuffled,lo,hi))
        eligible = keys[i][:,0] >= 0
        bands = lpc.predict_spectra([sources[j] for j in other],source.inputs)
        assert lpc.digest(bands,'<f4') == folds[i]['predicted']['band_f32le_sha256']
        waves,_ = midpoint.render(bands,estimates,i)
        assert lpc.digest(waves.pop('original'),'<f8') == previous['folds'][i]['baseline_wave_sha256']
        scores = {}
        for name,shape in estimates.items():
            diff = shape[eligible]-labels[i][eligible]
            diff -= diff.mean(axis=1,keepdims=True)
            np.random.seed(20261201+i)
            scores[name] = dict(estoi=float(stoi(source.pcm.astype(np.float64),waves[name],prior.RATE,extended=True)),
                median_eligible_shape_error_db=float(np.median(np.sqrt((diff*diff).mean(axis=1)))*20/np.log(10)),
                wave_sha256=lpc.digest(waves[name],'<f8'))
        assert abs(scores['base']['estoi']-previous['folds'][i]['ordered']['estoi']) < 1.e-8
        result.append(dict(target=source.name,frames=len(base),eligible=int(eligible.sum()),
                           donors=[sources[j].name for j in other],eligible_donor_frames=int((donor_keys[:,0]>=0).sum()),
                           **source.hashes,arms=scores))
        print(source.name, {k: (a['estoi'],a['median_eligible_shape_error_db']) for k,a in scores.items()},flush=True)
    deltas = {arm:[r['arms']['endpoint']['estoi']-r['arms'][arm]['estoi'] for r in result] for arm in ('base','shuffle')}
    med = {k:float(np.median(v)) for k,v in deltas.items()}
    files = [Path(__file__),HERE/'protocol.md',ridge.HERE/'run.py',ridge.HERE/'result.json',Path(midpoint.__file__)]
    receipt = dict(folds=result,public_centers=len(py),english=registered['english'],korean=registered['korean'],
                   median_paired_estoi_gain=med,material=all(med[k]>=.02 and min(deltas[k])>0 for k in med),
                   hashes={str(p.relative_to(prior.ROOT)):midpoint.digest(p) for p in files})
    with output.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        run(parser.parse_args().output)
