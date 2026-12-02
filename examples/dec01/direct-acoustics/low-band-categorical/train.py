"""Train the preregistered donor-only lookup and freeze all spectrum predictions for one fold."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from fields import keys
from tables import learned, predict

HERE=Path(__file__).resolve().parent
ACOUSTICS=HERE.parent
ROOT=HERE.parents[3]
STRONG=ROOT/'work/dec02-spectrum/speech-donor-duration'
DEFAULT=ROOT/'work/dec02-spectrum/low-band-categorical'
sys.path.append(str(ACOUSTICS/'speech-bound-features'))
from inputs import A1, HELD_SEOUL, SEOUL_DONORS, source_input

PROTOCOL='1bc93a92a1132665d9c4e1eb7db7691ea3212329f7b2fe66c7dddff2001e0880'
FIELD_PIN='32551b705f1eae62ff94e035aec37a8ed57ecc6347a8b8e565f0b37e7dd4ea05'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def checked(path, expected):
    if digest(path)!=expected:
        raise ValueError(f'changed study input {path}')
    return path


def supported(x):
    valid=(x>=0).all(axis=1)
    if not np.array_equal(valid,(x>=0).any(axis=1)):
        raise ValueError('unexpected partially observed category row')
    return valid


def training(work, fold):
    folder=work/'donors'
    manifest=read(folder/'manifest.json')
    if set(manifest['sources'])!=set(SEOUL_DONORS) or len(SEOUL_DONORS)!=12:
        raise ValueError('unexpected correction donors')
    fold_pins=manifest['folds'][fold]
    if fold_pins['fold']!=fold or fold_pins['target']!=A1[fold]:
        raise ValueError('unexpected frozen model or fold')
    modes,labels,speaker,targets,counts=[],[],[],[],{}
    for i,name in enumerate(SEOUL_DONORS):
        pin=manifest['sources'][name]
        with np.load(checked(folder/pin['file'],pin['sha256']),allow_pickle=False) as z:
            words,truth,coords=z['words'],z['mel'],z['coords']
        strong=fold_pins['outputs'][name]
        base=np.load(checked(folder/strong['file'],strong['sha256']),allow_pickle=False)
        np.testing.assert_array_equal(coords,np.arange(3000,11000))
        if base.shape!=(8000,32) or truth.shape!=base.shape or not np.isfinite(truth).all():
            raise ValueError('invalid donor band dimensions or values')
        cat=keys(words)
        valid=supported(cat)
        mode=words[valid,0].copy()
        residual=truth[valid,:19].astype(np.float64)-base[valid,:19]
        for value in np.unique(mode):
            at=mode==value
            residual[at]-=residual[at].mean(axis=0)
        counts[name]=dict(total_frames=len(valid), eligible=int(valid.sum()),
                          by_mode={str(int(m)):int(np.count_nonzero(mode==m)) for m in np.unique(mode)})
        modes.append(mode);labels.append(cat[valid]);targets.append(residual)
        speaker.append(np.full(len(residual),i,np.int16))
    return tuple(np.concatenate(x) for x in (modes,labels,speaker,targets)),counts,digest(folder/'manifest.json')


def fold_predictions(work, fold):
    checked(HERE/'protocol.md',PROTOCOL)
    checked(HERE/'fields.py',FIELD_PIN)
    (modes,labels,speakers,y),counts,manifest_hash=training(work,fold)
    single,joint,a,b,audit=learned(modes,labels,speakers,y)
    out=work/'out'
    out.mkdir(exist_ok=True)
    wfile=out/f'weights-{fold}.npz'
    model={'additive_scale':np.asarray(a),'joint_scale':np.asarray(b)}
    for i,t in enumerate(single+joint):
        model.update({f'axes_{i}':np.asarray(t.axes),f'keys_{i}':t.allowed,f'values_{i}':t.values})
    with wfile.open('xb') as f:
        np.savez_compressed(f,**model)
    reference=read(checked(ACOUSTICS/'speech-donor-duration/results.json',
        '2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95'))
    tests=(A1[fold],)+(HELD_SEOUL if fold==0 else ())
    outputs={}
    for name in tests:
        row,=[r for r in reference['sources'] if r['source']==name]
        path=STRONG/'out'/(name+'.npz')
        with np.load(checked(path,row['predictions_sha256']),allow_pickle=False) as z:
            base=z['candidate']
        direct=source_input(name)
        words,coords=direct['words'],direct['coords']
        if len(coords)!=len(base) or row['calibration_fold']!=fold:
            raise ValueError('unexpected held-out source timeline or fold')
        cat=keys(words)
        valid=supported(cat)
        eligible_modes=words[valid,0]
        additive,one_cov=predict(single,eligible_modes,cat[valid]);additive*=a
        interactions,multi_cov=predict(joint,eligible_modes,cat[valid]);interactions*=b
        combined=additive+interactions
        order=np.arange(len(combined))
        for m in np.unique(eligible_modes):
            ix=np.flatnonzero(eligible_modes==m)
            order[ix]=np.random.default_rng([20270106,fold,int(m)]).permutation(ix)
        np.testing.assert_array_equal(eligible_modes,eligible_modes[order])
        spectra={'baseline':base}
        for arm,delta in [('additive',additive),('joint',combined),('shuffle',combined[order])]:
            val=base.copy()
            val[valid,:19]=np.clip(base[valid,:19]+np.clip(delta,-1,1),0,20)
            np.testing.assert_array_equal(val[:,19:],base[:,19:])
            np.testing.assert_array_equal(val[~valid],base[~valid])
            spectra[arm]=val
        dest=out/(name+'.npz')
        with dest.open('xb') as f:
            np.savez_compressed(f,modes=words[:,0],**spectra)
        outputs[name]=dict(sha256=digest(dest),baseline_file_sha256=digest(path), frames=len(base),eligible=int(valid.sum()),
                           changed_band_frames={k:int(np.sum(np.any(v[:,:19]!=base[:,:19],axis=1))) for k,v in spectra.items()},
                           above_unit_correction=int(np.sum(np.abs(combined)>1)),rows_reordered=int(np.sum(order!=np.arange(len(order)))),
                           table_covered_rows={**one_cov,**multi_cov})
    receipt=dict(fold=fold,target=A1[fold],protocol_sha256=PROTOCOL,donor_ids=list(SEOUL_DONORS),donor_frames=counts,
                 source_manifest_sha256=manifest_hash, weights_sha256=digest(wfile),calibration=audit,predictions=outputs,
                 code_sha256={p:digest(HERE/p) for p in ('fields.py','tables.py','train.py','donors.py')})
    with (out/f'fit-{fold}.json').open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False);f.write('\n')
    print(f'Frozen fold {fold}, {len(y)} donor frames, additive {a:.4f}, joint {b:.4f}',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--fold',type=int,choices=range(4),required=True)
    args=p.parse_args()
    fold_predictions(args.work,args.fold)
