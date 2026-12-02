"""Project untouched middle intervals of twelve prior correction donors with frozen models."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = HERE.parents[3]
SPECTRUM = ROOT/'work/dec02-spectrum'
DURATION = SPECTRUM/'speech-donor-duration'
PREVIOUS = SPECTRUM/'intelligibility-training/ridge'
SEOUL = ROOT/'work/dec01-iq/seoul-speech/prepared'
FEATURES = ROOT/'work/dec01-iq/seoul-temporal/features'
DEST = SPECTRUM/'low-band-categorical/donors'
DONORS = ('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
CROP = slice(3000,11000)
COORDS = np.arange(3000,11000,dtype=np.int64)
REGISTRATION = 'c443a6eb302e23788404da7ab5ff8801009e0ffe51a3cc1c1303968afa45babc'
MEL_PINS = '7286b6901c496c6142c337eeb0c7c2a9cd7d1db07b95aaa8bfa4b510de7f1fa1'
sys.path[:0] = [str(ACOUSTICS/'speech-generalization'),str(ACOUSTICS/'intelligibility-training')]
from prepare_korean import direct_words, prior, VISIBLE
from physical_features import physical_features
from correction_features import feature_matrix


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'Frozen source digest differs: {path}')
    return path


def raw_hash(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_bytes())


def save(path, writer):
    path.parent.mkdir(exist_ok=True,parents=True)
    with NamedTemporaryFile('wb',dir=path.parent,delete=False) as handle:
        writer(handle)
    Path(handle.name).replace(path)


def acoustic_inputs(words):
    mask=np.broadcast_to(VISIBLE,words.shape)
    sparse=prior.acoustic_features(words,mask)
    chunks=[physical_features(words[i:i+1024],mask[i:i+1024]) for i in range(0,len(words),1024)]
    return sparse,np.concatenate(chunks)


def predict(sparse, physical, weights):
    ridge, correction = weights
    base=sparse[:,ridge['band_keep']] @ ridge['band_coef'].T + ridge['band_intercept']
    base=np.clip(base,ridge['band_low'],ridge['band_high'])
    x=np.clip((feature_matrix(base,physical)-correction['mean'])/correction['scale'],-6,6)
    # The published 96-unit bounded residual in its forward pass. These are
    # frozen candidate weights; no optimizer or calibration is constructed.
    h=np.tanh(x @ correction['candidate_0']+correction['candidate_1'])
    t=np.tanh((h @ correction['candidate_2']+correction['candidate_3'])/2)
    bands=np.clip(base+2*t,0,20)
    if not np.isfinite(bands).all() or bands.dtype!=np.float32 or bands.shape!=(len(physical),32):
        raise ValueError('invalid frozen strong inference')
    return base,bands


def load_weights(fold, row, registry):
    previous=load_json(check(DURATION/'ridge'/f'fold-{fold}.json',row['ridge_receipt_sha256']))
    expected=[r['name'] for i,r in enumerate(registry['A1']) if i!=fold]
    if ([r['name'] for r in previous['training']['donors']]!=expected or previous['training']['excluded_A1']!=row['target']
            or row['donor_ids']!=expected+list(DONORS) or previous['fold']!=fold):
        raise ValueError('published strong donor split differs from the authorized split')
    a=check(DURATION/'ridge/models'/f'fold-{fold}.npz',previous['model_sha256'])
    b=check(DURATION/'out'/f'weights-{fold}.npz',row['continued_weights_sha256'])
    with np.load(a,allow_pickle=False) as small, np.load(b,allow_pickle=False) as net:
        weights=({k:small[k] for k in small.files},
                 {k:net[k] for k in ('mean','scale','candidate_0','candidate_1','candidate_2','candidate_3')})
    if weights[1]['candidate_0'].shape!=(539,96) or weights[1]['candidate_2'].shape!=(96,32):
        raise ValueError('expected the published candidate architecture')
    return weights,previous


def heldout_check(fold, row, registration, weights):
    name=row['target']
    if registration['name']!=name:
        raise ValueError('held-out A1 target does not match its fold')
    source=ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192'
    words=direct_words(check(source,registration['stream_sha256']))
    _, bands=predict(*acoustic_inputs(words),weights)
    pin=row['predictions'][name]
    path=check(DURATION/'out'/(name+'.npz'),pin['sha256'])
    with np.load(path,allow_pickle=False) as archive:
        np.testing.assert_array_equal(bands,archive['candidate'])
    return dict(source=name,frames=len(words),stream_sha256=registration['stream_sha256'],
                prediction_archive_sha256=pin['sha256'],strong_bands_sha256=raw_hash(bands),
                observed_only=True,published_candidate_bit_identical=True)


def save_source(root, name, pin, words, physical):
    # Open acoustic labels only after all four receiver forecasts have been saved.
    path=check(FEATURES/(name+'.npz'),pin['sha256'])
    with np.load(path,allow_pickle=False) as archive:
        np.testing.assert_array_equal(physical,archive['continuous'])
        mel=archive['bands'][CROP]
    if mel.shape!=(8000,32) or mel.dtype!=np.float32 or not np.isfinite(mel).all():
        raise ValueError(f'{name} has invalid stock log-mel targets')
    crop_words=words[CROP]
    dest=root/(name+'.npz')
    save(dest,lambda f:np.savez_compressed(f,words=crop_words,mel=mel,coords=COORDS))
    return dict(file=dest.name,sha256=digest(dest),frames=len(COORDS),source_sha256=pin['source_sha256'],
                stream_sha256=pin['stream_sha256'],stock_pcm_sha256=pin['stock_pcm_sha256'],
                stock_feature_cache_sha256=pin['sha256'],words_sha256=raw_hash(crop_words),mel_sha256=raw_hash(mel))


def run(root):
    published=load_json(check(ACOUSTICS/'speech-donor-duration/training.json',REGISTRATION))
    meta=load_json(check(ACOUSTICS/'seoul-temporal/receipt.json',MEL_PINS))
    pins={r['speaker']:r for r in meta['training_sources'] if r['speaker'] in DONORS}
    registered_hash='79cb624920788de01a09a7cae998d05ca47665d0d4e68ada7929eff5e0880a6d'
    registry=load_json(check(PREVIOUS/'manifest.json',registered_hash))
    if list(pins)!=list(DONORS) or set(registry['held_out_Seoul']) & set(pins):
        raise ValueError('donor/source separation differs from the registered cohort')
    models,folds,prefixes=[],[],[]
    for i,row in enumerate(published['folds']):
        weights,previous=load_weights(i,row,registry)
        verified=heldout_check(i,row,registry['A1'][i],weights)
        models.append(weights); prefixes.append(previous['original_donor_prefix_checks'])
        folds.append(dict(fold=i,target=row['target'],ridge_model_sha256=previous['model_sha256'],
                          correction_model_sha256=row['continued_weights_sha256'],heldout_check=verified,outputs={}))
    sources={}
    for name in DONORS:
        pin=pins[name]
        stream=check(SEOUL/name/'speech.192',pin['stream_sha256'])
        words=direct_words(stream)
        if (words.shape!=(12000,33) or words[:,~VISIBLE].any()
                or raw_hash(words[:,VISIBLE])!=registry['Seoul'][name]['direct_octets_sha256']):
            raise ValueError(f'unexpected whole 240 s donor direct data for {name}')
        sparse,physical=acoustic_inputs(words)
        for i,weights in enumerate(models):
            ridge,bands=predict(sparse,physical,weights)
            prefix=prefixes[i][name]
            path=check(PREVIOUS/f'fold-{i}'/(name+'.npy'),prefix['earlier_bands_sha256'])
            np.testing.assert_array_equal(ridge[:2400],np.load(path,allow_pickle=False))
            dest=root/f'fold-{i}'/(name+'.npy')
            save(dest,lambda f:np.save(f,bands[CROP],allow_pickle=False))
            folds[i]['outputs'][name]=dict(file=str(dest.relative_to(root)),sha256=digest(dest),
                                           bands_sha256=raw_hash(bands[CROP]),prefix_ridge_sha256=prefix['earlier_bands_sha256'])
        sources[name]=save_source(root,name,pin,words,physical)
        print(f'{name}: four frozen forecasts, 8000 samples each',flush=True)
    inputs=(Path(__file__),ACOUSTICS/'speech-generalization/prepare_korean.py',ACOUSTICS/'speech-generalization/physical_features.py',
            ACOUSTICS/'synthesis/score.py',ACOUSTICS/'intelligibility-training/correction_features.py')
    report=dict(sources=sources,folds=folds,files={str(p.relative_to(ROOT)):digest(p) for p in inputs},
                original_ridge_registry_sha256=registered_hash,duration_training_sha256=REGISTRATION,
                seoul_stock_registry_sha256=MEL_PINS,heldout_speakers_excluded=registry['held_out_Seoul'],
                full_stream_frames=12000,crop_frames_half_open=[3000,11000],crop_seconds_half_open=[60,220],
                prior_correction_seconds_half_open=[[0,48],[240,480]],initial_ridge_radius=1,correction_ridge_radius=4,
                interval_context='All inputs computed on complete 240 s streams. Each middle crop includes real context at both ends.',
                raw_word_octets=np.flatnonzero(VISIBLE).tolist(),unique_donor_frames=12*8000)
    save(root/'manifest.json',lambda f:f.write((json.dumps(report,indent=2,allow_nan=False)+'\n').encode()))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEST)
    with threadpool_limits(limits=1):
        run(parser.parse_args().output.resolve())
