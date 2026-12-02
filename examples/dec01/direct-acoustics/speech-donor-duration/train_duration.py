"""Continue the registered speech model with matched training budgets and donor identities."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
PRIOR = ACOUSTICS/'intelligibility-training'
sys.path.insert(0, str(PRIOR))
from inputs import (A1, A1_PINS, SEOUL_DONORS, WITHHELD, digest, direct_words, donor_targets,
                    direct_input, feature_matrix)
from model import Corrector

ROOT = HERE.parents[3]
WORK = ROOT/'work/dec02-spectrum/speech-donor-duration'
OLDER = ROOT/'work/dec02-spectrum/intelligibility-training'
SEOUL_IQ = ROOT/'work/dec02-spectrum/korean-word-wave'
PROTOCOL = '96d23fa0a355e08f849593434d53f41f00b41f2871e655ac1d5e764f73d36ded'
PRIOR_TRAINING = '87ab11fe3eaa5e9241f094578c11e4abbd3a342448ca963ac3abe52040cd6175'
BLOCK = 48
EPOCHS = 24


@dataclass
class Donor:
    x: np.ndarray
    base: np.ndarray
    mel: np.ndarray
    octave: np.ndarray
    threshold: float


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'file checksum mismatch for {path}')
    return path


def standardize(base, physical, mean, scale):
    return np.clip((feature_matrix(base, physical) - mean) / scale, -6, 6)


def coverage_digest(samples):
    return sha256(np.asarray(samples,dtype='<i4').tobytes()).hexdigest()


def make_donor(x, ridge, mel, octave, threshold=None):
    n = len(ridge)
    if (ridge.shape!=(n,32) or mel.shape!=(n,32) or octave.shape!=(n,15) or x.shape!=(n,539)
            or any(z.dtype!=np.float32 or not np.isfinite(z).all() for z in (x,ridge,mel,octave))):
        raise ValueError('incompatible donor acoustic arrays')
    if threshold is None:
        threshold = float(.02*np.percentile(octave.sum(axis=1), 95))
    return Donor(x,ridge,mel,octave,threshold)


def params(archive):
    weights=[archive[f'intelligibility_{i}'].copy() for i in range(4)]
    net=Corrector(weights[0].shape[0], seed=0)
    if any(a.shape!=b.shape or a.dtype!=np.float32 for a,b in zip(weights,net.weights,strict=True)):
        raise ValueError('wrong prior correction architecture')
    net.weights=weights
    return net


def collect(work, fold, mean, scale, info):
    target = info['target']
    local = [s for s in A1_PINS if s!=target]
    donors = local + list(SEOUL_DONORS)
    if donors != list(info['correction_donors']) or set(WITHHELD)&set(donors):
        raise ValueError('correction donor cohort changed')
    early=[]
    late={}
    receipts={}
    known_ext=json.loads((OLDER/'external/manifest.json').read_bytes())
    extra_ridge_receipt=json.loads((work/'ridge'/f'fold-{fold}.json').read_bytes())
    earlier_receipt=checked(OLDER/'models'/f'fold-{fold}.json',info['training_receipt_sha256'])
    old_fit=json.loads(earlier_receipt.read_bytes())
    for idx, name in enumerate(donors):
        ridge_path = OLDER/'ridge'/f'fold-{fold}'/(name+'.npy')
        base=np.load(checked(ridge_path,old_fit['donors'][name]['ridge_sha256']), allow_pickle=False)
        row=dict(initial_ridge_sha256=digest(ridge_path), early_frames=len(base))
        if name in local:
            phy=direct_input(name)
            mel,octave=donor_targets(name,len(base))
        else:
            path=checked(OLDER/'external'/(name+'.npz'),known_ext[name])
            with np.load(path, allow_pickle=False) as data:
                phy,mel,octave=(data[k] for k in ('physical','mel','octave'))
            row['early_training_sha256']=digest(path)
        old=make_donor(standardize(base,phy,mean,scale),base,mel,octave)
        early.append(old)
        if name in SEOUL_DONORS:
            path=work/'later'/name/'features.npz'
            new_path=work/'ridge'/f'fold-{fold}'/(name+'.npy')
            with np.load(path,allow_pickle=False) as data:
                phy,mel,octave=(data[k] for k in ('physical','mel','octave'))
            newbase=np.load(new_path,allow_pickle=False)
            if len(newbase)!=12000 or len(base)!=2400:
                raise ValueError('expected 48 early and 240 later seconds per Seoul donor')
            late[idx]=make_donor(standardize(newbase,phy,mean,scale),newbase,mel,octave,old.threshold)
            # Match the two independent preparation receipts and preserve their exact bytes.
            later_receipt=work/'later'/name/'manifest.json'
            later_hash, ridge_hash=digest(path),digest(new_path)
            later_data=json.loads(later_receipt.read_bytes())
            ridge_data=extra_ridge_receipt['later'][name]
            if (later_hash!=later_data['files']['features.npz'] or ridge_hash!=ridge_data['sha256']
                    or ridge_data['manifest_sha256']!=digest(later_receipt) or ridge_data['direct_octets_sha256']!=later_data['direct_octets_sha256']):
                raise ValueError(f'later input hashes for {name} missing from preparation receipts')
            row.update(later_preparation_sha256=digest(later_receipt), later_frames=len(newbase),
                       later_training_sha256=later_hash, later_ridge_sha256=ridge_hash)
        receipts[name]=row
    return donors, early, late, receipts


def update(net, batch, rate):
    mats=[np.stack([getattr(rec,k)[start:start+BLOCK] for rec,start in batch])
          for k in ('x','base','mel','octave')]
    thresholds=np.asarray([rec.threshold for rec,_ in batch],np.float32)
    return net.update(*mats,thresholds,'intelligibility',rate)


def shuffled_indices(modes,fold):
    rng=np.random.default_rng([20261206,93,fold])
    order=np.arange(len(modes))
    for mode in np.unique(modes):
        where=np.flatnonzero(modes==mode)
        order[where]=rng.permutation(where)
    np.testing.assert_array_equal(modes,modes[order])
    return order


def test_mode(name, n):
    if name in A1_PINS:
        path=checked(A1/name/'speech.192',A1_PINS[name]['encoded_sha256'])
        return direct_words(path)[:n,0]
    with np.load(SEOUL_IQ/name/'rx/native/direct-slots.npz',allow_pickle=False) as z:
        t=z['ticks']
        valid=~np.isin((t//3)>>16,[0x0f80,0x0f81])
        if not z['packet_ok'][valid].all() or np.any(np.diff(t[valid])!=1):
            raise ValueError('incomplete test projection')
        return z['direct_octets'][valid].reshape(-1,33)[:n,0]


def train(work, fold):
    checked(HERE/'protocol.md',PROTOCOL)
    previous=json.loads(checked(PRIOR/'training.json',PRIOR_TRAINING).read_bytes())
    info=previous['folds'][fold]
    weights=checked(OLDER/'models'/f'fold-{fold}-weights.npz',info['weights_sha256'])
    out=work/'out'
    out.mkdir(parents=True,exist_ok=True)
    with np.load(weights,allow_pickle=False) as data:
        net={k:params(data) for k in ('matched','candidate')}
        mean,scale=data['mean'],data['scale']
    names,early,late,provenance=collect(work,fold,mean,scale,info)
    local=[(i,s) for i,r in enumerate(early) if i not in late for s in range(0,len(r.x)-BLOCK+1,BLOCK)]
    external=[(i,s) for i,r in enumerate(early) if i in late for s in range(0,len(r.x)-BLOCK+1,BLOCK)]
    visited={i:set() for i in late}
    history=[]
    update_count=0
    for epoch in range(EPOCHS):
        rng=np.random.default_rng([20261231,fold,18+epoch])
        blocks=local + [external[k] for k in rng.choice(len(external),min(len(external),2*len(local)),replace=False)]
        rng.shuffle(blocks)
        options={i:iter(np.random.default_rng([20261206,fold,epoch,SEOUL_DONORS.index(names[i])]).permutation(300)) for i in late}
        selected=[]
        from_late=0
        for idx,start in blocks:
            if idx in late:
                block=int(next(options[idx]))
                visited[idx].add(block)
                if block>=50:
                    selected.append((late[idx],(block-50)*BLOCK))
                    from_late+=1
                else:
                    selected.append((early[idx],block*BLOCK))
            else:
                selected.append((early[idx],start))
        sums={k:0. for k in net}
        rate=.0005 if epoch<16 else .00018
        for s in range(0,len(blocks),8):
            matched=[(early[i],start) for i,start in blocks[s:s+8]]
            count=len(matched)
            sums['matched']+=count*update(net['matched'],matched,rate)
            sums['candidate']+=count*update(net['candidate'],selected[s:s+8],rate)
            update_count+=1
        history.append(dict(epoch=epoch+1,total_blocks=len(blocks),added_interval_blocks=from_late,
            losses={k:v/len(blocks) for k,v in sums.items()}, matched_draw_order_sha256=coverage_digest(blocks)))
        if (epoch+1)%8==0:
            print(f'fold {fold}, epoch {epoch+1}, losses {history[-1]["losses"]}',flush=True)
    new_weights=out/f'weights-{fold}.npz'
    with new_weights.open('xb') as f:
        np.savez_compressed(f,mean=mean,scale=scale,**{f'{k}_{i}':v for k,n in net.items() for i,v in enumerate(n.weights)})
    outputs={}
    for name, ref in info['predictions'].items():
        basepath=OLDER/'ridge'/f'fold-{fold}'/(name+'.npy')
        base=np.load(checked(basepath,ref['ridge_sha256']),allow_pickle=False)
        x=standardize(base,direct_input(name,len(base),SEOUL_IQ),mean,scale)
        with np.load(checked(OLDER/'models'/(name+'.npz'),ref['sha256']),allow_pickle=False) as z:
            prior=z['intelligibility']
        bands={k:n.forward(x,base)[0] for k,n in net.items()}
        order=shuffled_indices(test_mode(name,len(base)),fold)
        path=out/(name+'.npz')
        with path.open('xb') as f:
            np.savez_compressed(f, prior=prior, **bands, shuffled=bands['candidate'][order])
        outputs[name]=dict(sha256=digest(path), frames=len(base))
    result=dict(fold=fold,target=info['target'],donors=names,protocol_sha256=PROTOCOL,
                previous_weights_sha256=digest(weights),new_weights_sha256=digest(new_weights),
                prior_training_sha256=PRIOR_TRAINING,input_provenance=provenance,predictions=outputs,
                total_training_updates_per_arm=update_count,history=history,
                unique_seoul_blocks_per_speaker={names[i]:len(b) for i,b in visited.items()},
                unique_later_blocks_per_speaker={names[i]:sum(v>=50 for v in b) for i,b in visited.items()},
                train_script_sha256=digest(Path(__file__)))
    with (out/f'fold-{fold}.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--fold',type=int,choices=range(4),required=True)
    a=p.parse_args()
    train(a.work,a.fold)
