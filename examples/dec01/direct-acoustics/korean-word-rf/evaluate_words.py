"""Verify all receiver outputs before scoring the externally segmented Korean words."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from lexical import ARMS, DIRECT, SHUFFLES, fit, predict
from prepare_words import CLASSES, FOLDS, HERE, PROTOCOL_HASH, ROOT, digest


def recover(work, tokens):
    result={}
    radio=[]
    index={k:i for i,k in enumerate(tokens)}
    for fold in range(2):
        for variant in range(2):
            key=f'{fold}{variant}'
            rx=work/('rx-'+key)
            tx=work/('tx-'+key)
            record=json.loads((tx/'sender.json').read_bytes())
            ids=record['ids']
            if sorted(k for k in ids if k!='padding')!=sorted(k for k in tokens if tokens[k]['fold']==fold):
                raise ValueError('test inventory disagrees with the registered fold')
            with np.load(rx/'native/direct-slots.npz', allow_pickle=False) as archive:
                ticks=archive['ticks']
                data=~np.isin((ticks//3)>>16,[0x0f80,0x0f81])
                if not data.any() or np.any(np.diff(ticks[data])!=1):
                    raise ValueError('received timeline has a gap')
                received=archive['direct_octets'][data]
                mask=archive['direct_octet_mask'][data]
                np.testing.assert_array_equal(mask, np.broadcast_to(DIRECT, received.shape))
                words=np.where(mask,received,np.uint8(0)).reshape(-1,33)
            expected=np.concatenate([tokens[k]['words'] if k!='padding' else np.zeros((6,33),np.uint8) for k in ids])
            np.testing.assert_array_equal(words,expected)
            if digest(tx/'challenge.wav') != record['iq_sha256']:
                raise ValueError('unexpected IQ digest')
            model=work/f'model-{fold}.npz'
            donors={p:digest(work/'tokens'/(p+'.npz')) for p in FOLDS[1-fold]}
            with np.load(model,allow_pickle=False) as z:
                if json.loads(str(z['metadata']))!=dict(protocol_sha256=PROTOCOL_HASH,donors=donors):
                    raise ValueError('unexpected donor cohort')
            scores=rx/'scores.npz'
            with np.load(scores,allow_pickle=False) as z:
                if set(z.files)!=set(ARMS):
                    raise ValueError('missing control')
                if variant not in result:
                    result[variant]={k:np.full((len(tokens),5),np.nan) for k in ARMS}
                keep=np.array([i for i,name in enumerate(ids) if name!='padding'])
                target=[index[ids[i]] for i in keep]
                for arm in ARMS:
                    values=z[arm]
                    if values.shape!=(len(ids),5) or not np.isfinite(values).all():
                        raise ValueError('invalid blind decisions')
                    result[variant][arm][target]=values[keep]
            radio.append(dict(fold=fold,variant=variant,words=len(words),padding_trials=ids.count('padding'),
                              matched_octets=len(words)*22,matched_lexical_octets=(len(ids)-ids.count('padding'))*6*22,
                              received_direct_sha256=sha256(words[:,DIRECT].tobytes()).hexdigest(),
                              model_sha256=digest(model),scores_sha256=digest(scores),
                              projection_sha256=digest(rx/'native/direct-slots.npz'),
                              **{k:record[k] for k in ('iq_sha256','modulator_sha256','packets_sha256')}))
    for arm in ARMS:
        if not np.isfinite(result[0][arm]).all():
            raise ValueError('missing received trials')
        np.testing.assert_array_equal(result[0][arm],result[1][arm])
    if len({r['iq_sha256'] for r in radio})!=4:
        raise ValueError('independent transmitters repeated a recording')
    return result[0],radio


def offline(rows):
    y=np.array([r['y'] for r in rows])
    folds=np.array([r['fold'] for r in rows])
    out={}
    for key in ('clean','duration'):
        x=np.asarray([np.ravel(r[key]) for r in rows],np.float64)
        score=np.zeros((len(x),5))
        for f in range(2):
            use=folds==f
            score[use]=predict(fit(x[~use],y[~use]),x[use])
        out[key]=score
    return out


def matched_duration(y,n):
    choose=np.random.default_rng(52879)
    selected=[]
    for v in np.unique(n):
        groups=[np.flatnonzero((n==v)&(y==i)) for i in range(5)]
        take=min(map(len,groups))
        for group in groups:
            selected.extend(choose.choice(group,size=take,replace=False))
    return np.sort(selected)


def balanced(cm):
    return np.mean(np.diagonal(cm,axis1=-2,axis2=-1)/cm.sum(axis=-1),axis=-1)


def scores(rows, predictions):
    from sklearn.metrics import confusion_matrix
    y=np.array([r['y'] for r in rows])
    n=np.array([r['duration'] for r in rows])
    person=np.array([r['person'] for r in rows])
    people=FOLDS[0]+FOLDS[1]
    matched=matched_duration(y,n)
    records={}
    confusions={}
    match_confs={}
    for arm,out in predictions.items():
        guess=np.argmax(out,axis=1)
        confusions[arm]=np.stack([confusion_matrix(y[person==p],guess[person==p],labels=np.arange(5)) for p in people])
        match_confs[arm]=confusion_matrix(y[matched],guess[matched],labels=np.arange(5))
    confusions['shuffle_mean']=np.mean([confusions[k] for k in SHUFFLES],axis=0)
    match_confs['shuffle_mean']=np.mean([match_confs[k] for k in SHUFFLES],axis=0)
    draws=np.random.default_rng(19371).integers(0,16,(10000,16))
    sims={}
    for arm,per_person in confusions.items():
        cm=per_person.sum(axis=0)
        sims[arm]=balanced(per_person[draws].sum(axis=1))
        records[arm]=dict(balanced_accuracy=float(balanced(cm)),by_fold=balanced(per_person.reshape(2,8,5,5).sum(axis=1)).tolist(),
                ci95_speakers=np.quantile(sims[arm],[.025,.975]).tolist(),confusion=cm.tolist(),
                recall_by_class=(cm.diagonal()/cm.sum(axis=1)).tolist(),matched_duration_balanced=float(balanced(match_confs[arm])))
    delta={}
    for key in ('mode','shuffle_mean','duration'):
        a,b=records['direct'],records[key]
        delta[key]=dict(difference=a['balanced_accuracy']-b['balanced_accuracy'],
                        ci95_speakers=np.quantile(sims['direct']-sims[key],[.025,.975]).tolist(),
                        by_fold=(np.array(a['by_fold'])-b['by_fold']).tolist())
    gate=(records['direct']['balanced_accuracy']>=.45 and records['clean']['balanced_accuracy']>=.6 and
          min(delta['mode']['by_fold'])>0 and all(v['difference']>=.10 and v['ci95_speakers'][0]>0 for v in delta.values()))
    return dict(tokens=len(y),counts=np.bincount(y).tolist(),matched_duration_counts=np.bincount(y[matched]).tolist(),
                matched_duration_values=np.unique(n[matched]).tolist(),arms=records,differences=delta,qualified=gate)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    tokens={}
    hashes={}
    for f,group in enumerate(FOLDS):
        for person in group:
            path=a.work/'tokens'/(person+'.npz')
            hashes[person]=digest(path)
            with np.load(path,allow_pickle=False) as z:
                local={k:z[k] for k in ('words','clean','y','duration')}
            for i in range(len(local['y'])):
                tokens[f'{person}-{i}']=dict(fold=f,person=person,**{k:v[i] for k,v in local.items()})
    predictions,radio=recover(a.work,tokens)
    rows=list(tokens.values())
    predictions.update(offline(rows))
    files=['prepare_words.py','lexical.py','send_fit.py','classify_words.py','evaluate_words.py']
    hashes_code={f:digest(HERE/f) for f in files}
    for p in [HERE.parent/'vowel-korean/prepare.py',HERE.parent/'vowel-korean/result.json',HERE.parent/'speech-generalization/physical_features.py',
              HERE.parent/'sentence-rf/features.py',HERE.parent/'partial-speech-rf/transmit.py',HERE.parent/'partial-speech-rf/render.py']:
        hashes_code[str(p.relative_to(ROOT))]=digest(p)
    report=dict(protocol_sha256=PROTOCOL_HASH,classes=CLASSES,folds=FOLDS,prepared_sha256=hashes,
                code_sha256=hashes_code,radio=radio,replication_exact=True,**scores(rows,predictions))
    with a.output.open('x') as target:
        json.dump(report,target,indent=2,allow_nan=False,ensure_ascii=False)
        target.write('\n')


if __name__=='__main__':
    main()
