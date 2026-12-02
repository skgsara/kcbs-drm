"""Vocabulary-independent Korean phone-contrast discrimination on source-disjoint authored RF."""
from hashlib import file_digest,sha256
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/korean-contrast-abx'
PROTO='f3f1d39ae0e59b64caaa1184d42fa37cdfc5d482d700741c54e04a4975ccc79e'
PANELS='b12dfdea5b02524a539c75534212d840532f175066add586e6ffcd715921ae47'
SOURCE='daced22cf3095798b4baca996d0d5158d88cfd3215a86e7988a63a497788ca0f'
FEATURES='692bcd4b12fca4a3ef04a3da0ca96b35d2e8ebd0dc19fe77ad1819add0501014'
SEED=2026120441
PRIMARY='donor120_lexically_disjoint'
SECONDARY='other_heldout_lexically_disjoint'
GROUPS=(slice(0,2),slice(2,8),slice(8,24),slice(24,40),slice(40,72),slice(72,83))


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'Unexpected hash at {path}')
    return path


def load(path,pin):
    return json.loads(check(path,pin).read_bytes())


def normalization(a,floor):
    return a.mean(axis=0,dtype='f8').astype('f4'),np.maximum(floor,a.std(axis=0,dtype='f8')).astype('f4')


def norm(a,n):
    return np.clip((a-n[0])/n[1],-4,4)


def input_features():
    receipt=load(WORK/'features/manifest.json',FEATURES)
    if receipt['source_manifest_sha256']!=SOURCE:
        raise ValueError('Changed speaker/source inventory')
    data={}
    for role in ('training','held_out'):
        for speaker,info in receipt[role].items():
            path=WORK/'features'/f'{speaker}.npz'
            with np.load(check(path,info['sha256']),allow_pickle=False) as z:
                data[speaker]={name:z[name] for name in z.files}
    donors=sorted(receipt['training'])
    clean=normalization(np.concatenate([data[n]['stock'] for n in donors]),.1)
    phys=normalization(np.concatenate([data[n]['physical'][:,232:] for n in donors]),.125)
    for row in data.values():
        for a in ('stock','released','protected'):
            if a in row:
                row[a]=norm(row[a],clean)
        row['bytes']=np.ascontiguousarray(row['physical'][:,8:176].astype(np.uint8))
        row['numeric']=norm(row['physical'][:,232:],phys)
        del row['physical']
    # Identical random donor row pairs set the units of each distance; labels play no role.
    rng=np.random.default_rng(SEED)
    i,j=rng.integers(6000*len(donors),size=(2,60000))
    mode=np.concatenate([data[n]['mode'] for n in donors])
    bits=np.concatenate([data[n]['bytes'] for n in donors])
    numeric=np.concatenate([data[n]['numeric'] for n in donors])
    scales=[np.mean(mode[i]!=mode[j]),np.mean(bits[i]!=bits[j])]
    for g in GROUPS:
        scales.append(np.mean(np.abs(numeric[i,g]-numeric[j,g]),dtype='f8'))
    return data,np.maximum(.01,np.array(scales)),set(donors)


def slots(t):
    l,c,e,r=[t[k] for k in ('trip_start','start','end','trip_end')]
    if not l<c<e<r:
        raise ValueError('Zero-duration phone')
    # The center exists only on the native 20 ms grid. Use a containing word for every point.
    clocks=[c-min(320,(c-l)/2),*[c+(e-c)*v/10 for v in (1,3,5,7,9)],e+min(320,(r-e)/2)]
    return (np.asarray(clocks)//640).astype(int)


def estimate_dist(a,b,ra,rb,slots_a,slots_b,scales,queries):
    mode=float(np.mean(ra['mode'][slots_a]!=rb['mode'][slots_b]))
    bits=np.mean(ra['bytes'][slots_a]!=rb['bytes'][slots_b])
    da=ra['numeric'][slots_a]
    db=rb['numeric'][slots_b]
    physical=np.mean([np.mean(np.abs(da[:,g]-db[:,g]),dtype='f8')/factor for g,factor in zip(GROUPS,scales[2:])])
    out={'mode':mode,'direct':.5*mode/scales[0]+.25*bits/scales[1]+.25*physical}
    for label,qa,pb in queries:
        d=ra[qa][slots_a].astype(float)-rb[pb][slots_b].astype(float)
        out[label]=float(np.sqrt(np.mean(d*d,axis=1)).mean())
    return out


def choice(first,second):
    return (float(first<second)+.5*float(first==second))


def duration(a,b):
    return .5*(abs(np.log((a['end']-a['start'])/(b['end']-b['start'])))+
               abs(np.log((a['trip_end']-a['trip_start'])/(b['trip_end']-b['trip_start']))))


def decisions(panel,tokens,data,scales,donors,key):
    out=[]
    for xid,aid,bid in panel:
        x,a,b=(tokens[i] for i in (xid,aid,bid))
        if not (x['left']==a['left']==b['left'] and x['right']==a['right']==b['right']
                and x['phone']==a['phone'] and x['phone']!=b['phone']
                and a['speaker']==b['speaker'] and len({q['word'] for q in (x,a,b)})==3
                and len({q['spoken'] for q in (x,a,b)})==3):
            raise ValueError('Changed minimal context, lexical tie or label')
        if (key.startswith('donor120')!=(a['speaker'] in donors)) or x['speaker'] in donors:
            raise ValueError('Unexpected donor identity')
        qa=[(k,k,'stock') for k in ('stock','released','protected')]
        if key in (SECONDARY,'same_heldout_lexically_disjoint'):
            qa += [(k+'_matched',k,k) for k in ('released','protected')]
        rx,raa,rbb=[data[t['speaker']] for t in (x,a,b)]
        sx,sa,sb=[slots(t) for t in (x,a,b)]
        readings={'duration':(duration(x,a),duration(x,b))}
        for delta in (0,100):
            cut=(sx+delta)%len(rx['mode'])
            positive=estimate_dist(x,a,rx,raa,cut,sa,scales,qa)
            negative=estimate_dist(x,b,rx,rbb,cut,sb,scales,qa)
            for arm in positive:
                name=arm+('_shift' if delta else '')
                readings[name]=(positive[arm],negative[arm])
        flip=sha256('|'.join((xid,aid,bid)).encode()).digest()[0]%2
        success={}
        for name,(da,db) in readings.items():
            left,right=(db,da) if flip else (da,db)
            score=choice(right,left) if flip else choice(left,right)
            if score!=choice(da,db) or score+choice(db,da)!=1.:
                raise ValueError('Order or tie handling failed')
            success[name]=score
        out.append(dict(x=xid,a=aid,b=bid,speaker=x['speaker'],position=x['syllable_position'],
                        center=x['phone'],alternative=b['phone'],distances=readings,scores=success))
    return out


def summary(rows):
    speakers=sorted({r['speaker'] for r in rows})
    arms=rows[0]['scores']
    by_speaker={}
    for sp in speakers:
        panel=[r for r in rows if r['speaker']==sp]
        by_speaker[sp]={k:float(np.mean([r['scores'][k] for r in panel])) for k in arms}
    rng=np.random.default_rng(SEED)
    take=rng.integers(len(speakers),size=(10000,len(speakers)))
    def report(vec,threshold):
        return dict(mean=float(vec.mean()),count_above=int((vec>threshold).sum()),
                    speaker_bootstrap_95=np.quantile(vec[take].mean(axis=1),[.025,.975]).tolist())
    series={k:np.array([by_speaker[s][k] for s in speakers]) for k in arms}
    metrics={k:{**report(v,.5),'pooled':float(np.mean([r['scores'][k] for r in rows]))} for k,v in series.items()}
    paired={'direct_minus_mode':report(series['direct']-series['mode'],0),
            'protected_minus_stock':report(series['protected']-series['stock'],0),
            'protected_minus_released':report(series['protected']-series['released'],0)}
    for k,vec in series.items():
        if k+'_shift' in series:
            paired[k+'_minus_shift']=report(vec-series[k+'_shift'],0)
    ties=[r for r in rows if r['scores']['mode']==.5]
    positions={}
    for pos in sorted({r['position'] for r in rows}):
        cases=[r for r in rows if r['position']==pos]
        positions[pos]=dict(n=len(cases),pooled={k:float(np.mean([r['scores'][k] for r in cases])) for k in arms})
    return dict(n=len(rows),speakers=len(speakers),by_speaker=by_speaker,accuracy=metrics,paired=paired,
                mode_ties=dict(n=len(ties),direct_pooled=float(np.mean([r['scores']['direct'] for r in ties])) if ties else None),
                query_position=positions)


def run():
    check(HERE/'protocol.md',PROTO)
    annotation=load(HERE/'annotations.json',PANELS)
    tokens={}
    for values in annotation['tokens']:
        t=dict(zip(annotation['token_columns'],values,strict=True))
        tokens[t['speaker']+'.'+str(t['phone_index'])]=t
    data,scales,donors=input_features()
    results={}
    for k in (PRIMARY,SECONDARY,'same_heldout_lexically_disjoint','donor120_lexically_disjoint_surface_coda'):
        trials=decisions(annotation['trials'][k],tokens,data,scales,donors,k)
        results[k]={'summary':summary(trials),'rows':trials}
    if len(results[PRIMARY]['rows'])!=241:
        raise ValueError('Wrong primary panel')
    q=results[PRIMARY]['summary']
    def evidence(k):
        r=q['accuracy'][k]
        return r['speaker_bootstrap_95'][0]>.5 and r['count_above']>=6 and q['paired'][k+'_minus_shift']['mean']>0
    stock=q['accuracy']['stock']
    compare=q['paired']['direct_minus_mode']
    goals=dict(informative_clear_control=stock['mean']>=.65 and stock['speaker_bootstrap_95'][0]>.5 and stock['count_above']>=6,
               protected_discrimination=evidence('protected'),direct_discrimination=evidence('direct'),
               direct_adds_material_information=compare['mean']>=.05 and compare['speaker_bootstrap_95'][0]>0)
    return dict(protocol_sha256=PROTO,source_sha256=SOURCE,annotations_sha256=PANELS,features_sha256=FEATURES,
                scorer_sha256=digest(Path(__file__)),component_units=scales.tolist(),gates=goals,pools=results)


if __name__=='__main__':
    with (WORK/'result.json').open('x') as f:
        json.dump(run(),f,indent=2,allow_nan=False)
        f.write('\n')
