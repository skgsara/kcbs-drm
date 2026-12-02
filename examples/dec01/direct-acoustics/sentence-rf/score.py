"""Score frozen RF decisions and compare actor-matched natural English statements."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

from data import HERE, MANIFEST, PROTOCOL_HASH, cohort, digest, read
from features import ARMS, DIRECT, SHUFFLES, interval, pool, predict
from fit import fit
from classify_iq import read_test_projection

# The log-mel control shares the existing 32-band, 40 ms stock PCM analysis.
spec = importlib.util.spec_from_file_location('sentence_spectral', HERE.parent/'synthesis/score.py')
spectral = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = spectral
spec.loader.exec_module(spectral)


def verify_receivers(work, rows):
    ids = {r['id']:i for i,r in enumerate(rows)}
    results = {}
    radio = []
    for fold in range(3):
        for variant in range(2):
            label = f'{fold}{variant}'
            receiver, sender = work/('rx-'+label),work/('tx-'+label)
            scores_path = work/('blind-'+label)/'scores.json'
            scores = json.loads(scores_path.read_bytes())
            if set(scores) != set(ARMS) or any(np.shape(v)!=(128,) or not np.isfinite(v).all() for v in scores.values()):
                raise ValueError('incomplete blind decision file')
            order = json.loads((sender/'sender.json').read_bytes())
            indices = [ids[name] for name in order['ids']]
            if sorted(indices) != [i for i,r in enumerate(rows) if r['fold'] == fold]:
                raise ValueError('challenge omitted a class or an actor')
            model_path = work/f'model-{fold}.npz'
            with np.load(model_path,allow_pickle=False) as z:
                metadata=json.loads(str(z['metadata']))
            expected_donors=[r for r in rows if r['fold'] != fold]
            if (metadata['protocol_sha256']!=PROTOCOL_HASH or
                    metadata['donor_sources'] != [r['sha256'] for r in expected_donors] or
                    metadata['donor_actors'] != sorted({r['actor'] for r in expected_donors})):
                raise ValueError('donor provenance mismatch')
            _, rx = read_test_projection(receiver)
            sent = np.concatenate([read(rows[i]) for i in indices], axis=0)
            np.testing.assert_array_equal(rx,sent)
            if digest(sender/'challenge.wav') != order['iq_sha256']:
                raise ValueError('unexpected sender IQ')
            radio.append(dict(fold=fold,variant=variant,iq_sha256=order['iq_sha256'],
                              packets_sha256=order['packets_sha256'],modulator_sha256=order['modulator_sha256'],
                              projection_sha256=digest(receiver/'direct-slots.npz'),
                              received_direct_sha256=sha256(rx[:,DIRECT].tobytes()).hexdigest(),
                              matched_visible_octets=rx.shape[0]*22,
                              model_sha256=digest(model_path),scores_sha256=digest(scores_path)))
            if variant not in results:
                results[variant] = {arm:np.full(len(rows),np.nan) for arm in ARMS}
            for arm,s in scores.items():
                results[variant][arm][indices]=s
    for arm in ARMS:
        if not np.isfinite(results[0][arm]).all():
            raise ValueError('incomplete held-out trial set')
        np.testing.assert_array_equal(results[0][arm],results[1][arm])
    if len({r['iq_sha256'] for r in radio})!=6:
        raise ValueError('the RF control reused an IQ')
    return results[0],radio


def offline_arms(rows):
    features = dict(clean=[], source_duration=[])
    for r in rows:
        w,pcm = read(r,pcm=True)
        first,end = interval(w)
        profile=pool(spectral.spectral_labels(pcm), first,end)
        features['clean'].append(np.r_[first,end-first,profile.ravel()])
        features['source_duration'].append([r['source_samples_32k']/32000])
    y = np.array([r['label'] for r in rows])
    fold = np.array([r['fold'] for r in rows])
    scores = {}
    for key, x in features.items():
        scores[key] = np.empty(len(rows))
        x = np.asarray(x, dtype=np.float64)
        for f in range(3):
            chosen = fold==f
            weights = fit(x[~chosen],y[~chosen])
            scores[key][chosen]=predict(weights,x[chosen])
    return scores


def intervals(actor_values, draws):
    return np.quantile(actor_values[draws].mean(axis=1), [.025,.975]).tolist()


def summarize(rows, scores):
    actors = np.array([r['actor'] for r in rows])
    emotions = np.array([r['emotion'] for r in rows])
    y = np.array([r['label'] for r in rows])
    draws = np.random.default_rng(798241).integers(0,24,size=(10000,24))
    accuracy, matched, reports = {}, {}, {}
    for arm,s in scores.items():
        correct = (s>=0)==y
        accuracy[arm] = np.array([np.mean(correct[actors==actor]) for actor in range(1,25)])
        paired=[]
        for actor in range(1,25):
            m=[]
            for emotion in range(1,9):
                group=(actors==actor)&(emotions==emotion)
                margin=(s[group & (y==1)]-s[group & (y==0)]).item()
                m.append(.5*(1+np.sign(margin)))
            paired.append(np.mean(m))
        matched[arm]=np.array(paired)
    accuracy['shuffle_mean']=np.mean([accuracy[k] for k in SHUFFLES],axis=0)
    matched['shuffle_mean']=np.mean([matched[k] for k in SHUFFLES],axis=0)
    for key,a in accuracy.items():
        reports[key]=dict(accuracy=float(a.mean()),ci95_actor=intervals(a,draws),
                          by_fold=a.reshape(3,8).mean(axis=1).tolist(),by_actor=a.tolist(),
                          matched_pair_accuracy=float(matched[key].mean()),
                          matched_pair_ci95_actor=intervals(matched[key],draws))
    delta={}
    controls=('active_duration','mode','source_duration','shuffle_mean')
    for key in controls:
        diff=accuracy['direct']-accuracy[key]
        delta[key]=dict(difference=float(np.mean(diff)),ci95_actor=intervals(diff,draws),
                        by_fold=diff.reshape(3,8).mean(axis=1).tolist())
    qualifies=(reports['direct']['accuracy']>=.65 and reports['clean']['accuracy']>.80 and
               all(v['difference']>=.10 and min(v['by_fold'])>0 and v['ci95_actor'][0]>0 for v in delta.values()))
    return dict(arms=reports, direct_minus_controls=delta, qualified=qualifies)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    rows=cohort()
    decisions,radio=verify_receivers(a.work,rows)
    decisions.update(offline_arms(rows))
    sources=['data.py','fit.py','features.py','classify_iq.py','score.py','transmit_trials.py']
    consumed=[HERE/p for p in sources]+[HERE.parent/'partial-speech-rf/render.py', HERE.parent/'partial-speech-rf/transmit.py',
        HERE.parent/'vowel-rf/receive.py',HERE.parent/'speech-generalization/physical_features.py',HERE.parent/'synthesis/score.py']
    result=dict(protocol_sha256=PROTOCOL_HASH,manifest_sha256=digest(MANIFEST),actors=24,
                matched_pairs=192,utterances=384,replication_exact=True,radio=radio,
                code_sha256={str(p.relative_to(HERE.parent.parent.parent.parent)):digest(p) for p in consumed},
                **summarize(rows,decisions))
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    main()
