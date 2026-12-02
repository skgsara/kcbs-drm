"""Fit paired-EQ and clean-only donor corrections; freeze every original test prediction."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy import sparse
from scipy.linalg import solve
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
sys.path.append(str(ACOUSTICS/'low-band-categorical'))
import donors as backbone

ROOT = backbone.ROOT
WORK = ROOT/'work/dec02-spectrum/paired-spectral-encoding'
CLEAN = ROOT/'work/dec02-spectrum/low-band-categorical/donors'
CLEAN_PIN = '16ab30092b2a51885ef4d94a176cc4ad9ae8d51f8fddecc522c922474c453c60'
PROTOCOL = '86ffba9a30d2e7ec834bb25880aef20ae98bb2a4dd3038c291739145e65f9507'
ARMS = ('clean','lo_minus','lo_plus','hi_minus','hi_plus')
TARGET = slice(5,19)
C = 33
P = 44*16
N = 3100
OUTPUTS = 14


def load_metadata(work):
    backbone.check(HERE/'protocol.md',PROTOCOL)
    clean = backbone.load_json(backbone.check(CLEAN/'manifest.json',CLEAN_PIN))
    registration = backbone.load_json(backbone.check(ACOUSTICS/'speech-donor-duration/training.json',backbone.REGISTRATION))
    old = backbone.load_json(backbone.check(backbone.PREVIOUS/'manifest.json',clean['original_ridge_registry_sha256']))
    later = backbone.load_json(work/'encodings/manifest.json')
    if (later['protocol_sha256'] != PROTOCOL or tuple(later['sources']) != backbone.DONORS
            or later['scored_word_interval'] != [3050,6150] or later['context_word_interval'] != [3045,6155]):
        raise ValueError('Unexpected paired encoding registration')
    backbone.check(work/'encodings/baseline.json',later['baselines_sha256'])
    return clean,registration,old,later


def nibbles(words):
    if words.dtype != np.uint8 or words.ndim!=2 or words.shape[1]!=33 or words[:,~backbone.VISIBLE].any():
        raise ValueError('expected complete projection of only universally seen octets')
    visible=words[:,backbone.VISIBLE]
    columns = np.stack([visible >> 4,visible & 15],axis=2).reshape(-1,44)
    ids = (columns+16*np.arange(44,dtype=np.int32)).ravel()
    ptr = np.arange(len(words)+1,dtype=np.int32)*44
    return sparse.csr_matrix((np.ones(len(ids)),ids,ptr),shape=(len(words),P))


def continuous(bands):
    return np.column_stack([np.ones(len(bands)),bands.astype(np.float64)/10])


def sufficient(nibbles_x, nibble_gram, bands, truth):
    z=continuous(bands)
    y=truth[:,TARGET].astype(np.float64)-bands[:,TARGET]
    gram=np.empty((P+C,P+C))
    gram[:C,:C]=z.T@z
    gram[C:,:C]=nibbles_x.T@z
    gram[:C,C:]=gram[C:,:C].T
    gram[C:,C:]=nibble_gram
    return gram,np.vstack((z.T@y,nibbles_x.T@y))


def empty_moments():
    return {k:(np.zeros((C+P,C+P)),np.zeros((C+P,OUTPUTS))) for k in ('matched','augmented')}


def fit_source(name,work,clean,later,models,moments):
    directory=work/'encodings'/name
    source=backbone.load_json(backbone.check(directory/'manifest.json',later['source_receipts'][name]))
    for arm in ARMS:
        file=backbone.check(directory/(arm+'.npz'),later['sources_arms'][name][arm])
        with np.load(file,allow_pickle=False) as donor:
            words,context,truth=(donor[k] for k in ('words','context_words','mel'))
        if context.shape!=(N+10,33) or truth.shape!=(N,32) or truth.dtype!=np.float32:
            raise ValueError('donor arrays differ from the registered interval')
        np.testing.assert_array_equal(context[5:-5],words)
        if arm=='clean':
            pin=clean['sources'][name]
            with np.load(backbone.check(CLEAN/pin['file'],pin['sha256']),allow_pickle=False) as old:
                np.testing.assert_array_equal(words,old['words'][50:3150])
                np.testing.assert_array_equal(truth,old['mel'][50:3150])
        direct=nibbles(words)
        gram=(direct.T @ direct).toarray()
        large,physical=backbone.acoustic_inputs(context)
        for i,weights in enumerate(models):
            _, forecast=backbone.predict(large,physical,weights)
            baseline=forecast[5:-5]
            if arm=='clean':
                row=clean['folds'][i]['outputs'][name]
                anchor=np.load(backbone.check(CLEAN/row['file'],row['sha256']),allow_pickle=False)
                np.testing.assert_array_equal(baseline,anchor[50:3150])
            a,b=sufficient(direct,gram,baseline,truth)
            updates={'matched':1.,'augmented':.5} if arm=='clean' else {'augmented':.125}
            for key,weight in updates.items():
                mat,vec=moments[i][key]
                mat+=weight*a
                vec+=weight*b
    return source['arms']['clean']['npz_sha256']


def coefficients(moments):
    n=len(backbone.DONORS)*N
    results={}
    for name,(gram,response) in moments.items():
        if not np.isclose(gram[0,0],n,rtol=0,atol=1e-6):
            raise ValueError('inconsistent matched effective donor count')
        gram.flat[::len(gram)+1]+=n*.002
        gram[0,0]-=n*.002
        results[name]=solve(gram,response,assume_a='pos')
    return results


def final_prediction(strong, words, beta):
    correction=continuous(strong) @ beta[:C]+nibbles(words) @ beta[C:]
    result=strong.copy()
    result[:,TARGET]=strong[:,TARGET].astype(float)+.5*np.clip(correction,-1,1)
    return result


def test_inputs():
    # The held-out input loader opens direct octets and prior model inputs. Its
    # separate stock-reference accessors are never called in this estimator.
    spec=importlib.util.spec_from_file_location('paired_held_fields',ACOUSTICS/'speech-bound-features/inputs.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(work):
    clean,registration,old,later=load_metadata(work)
    models=[backbone.load_weights(i,r,old)[0] for i,r in enumerate(registration['folds'])]
    moments=[empty_moments() for _ in models]
    for n in backbone.DONORS:
        fit_source(n,work,clean,later,models,moments)
        print(f'{n}: sufficient statistics for four frozen strong models',flush=True)
    weights=[coefficients(m) for m in moments]
    inputs=test_inputs()
    out=work/'out'
    out.mkdir(parents=True,exist_ok=True)
    for i,r in enumerate(registration['folds']):
        beta=weights[i]
        params=out/f'weights-{i}.npz'
        backbone.save(params,lambda f:np.savez_compressed(f,**beta))
        predictions={}
        for name,pin in r['predictions'].items():
            if name in backbone.DONORS:
                raise ValueError('held-out source overlaps training donor')
            words=inputs.source_input(name)['words']
            f=backbone.check(backbone.DURATION/'out'/(name+'.npz'),pin['sha256'])
            with np.load(f,allow_pickle=False) as prior:
                strong=prior['candidate']
            if len(words)!=len(strong) or len(strong)!=pin['frames']:
                raise ValueError('different strong prediction and observation durations')
            arms={k:final_prediction(strong,words,v) for k,v in beta.items()}
            path=out/(name+'.npz')
            backbone.save(path,lambda f:np.savez_compressed(f,strong=strong,**arms))
            predictions[name]=dict(file=path.name,sha256=backbone.digest(path),frames=len(words),
                                   frozen_strong_npz_sha256=pin['sha256'],words_sha256=backbone.raw_hash(words))
        report=dict(fold=i,target=r['target'],protocol_sha256=PROTOCOL,code_sha256=backbone.digest(Path(__file__)),
                    training_speakers=backbone.DONORS,encodings_manifest_sha256=backbone.digest(work/'encodings/manifest.json'),
                    matched_frame_equivalent=len(backbone.DONORS)*N,regularization=.002,
                    clean_strong_matches_registered=True,weights_sha256=backbone.digest(params),predictions=predictions)
        backbone.save(out/f'fold-{i}.json',lambda f:f.write((json.dumps(report,indent=2,allow_nan=False)+'\n').encode()))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=WORK)
    with threadpool_limits(limits=1):
        run(parser.parse_args().work.resolve())
