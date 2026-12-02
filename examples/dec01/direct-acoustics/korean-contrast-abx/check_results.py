"""Independent audit of exact seven-region stock, protected, timing and mode ABX distances."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

ROOT=Path.cwd()
CODE=ROOT/'examples/dec01/direct-acoustics/korean-contrast-abx'
BASE=ROOT/'work/dec02-spectrum/korean-contrast-abx'
POOL='donor120_lexically_disjoint'


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def fixed_json(p,pin):
    if sha(p)!=pin:raise ValueError(f'Unexpected audit input at {p}')
    return json.loads(p.read_bytes())


def extract(token):
    left,start,end,right=(token[k] for k in ('trip_start','start','end','trip_end'))
    lo=start-min(320,(start-left)/2); hi=end+min(320,(right-end)/2)
    return np.floor(np.array([lo,*(start+a*(end-start) for a in (.1,.3,.5,.7,.9)),hi])/640).astype(int)


def run(feature_pin):
    ann=fixed_json(CODE/'annotations.json','b12dfdea5b02524a539c75534212d840532f175066add586e6ffcd715921ae47')
    feats=fixed_json(BASE/'features/manifest.json',feature_pin)
    tokens={};vectors={}
    for row in ann['tokens']:
        c=dict(zip(ann['token_columns'],row));tokens[c['speaker']+'.'+str(c['phone_index'])]=c
    for names in [feats['training'],feats['held_out']]:
        for k,v in names.items():
            p=ROOT/v['file'];assert sha(p)==v['sha256']
            with np.load(p,allow_pickle=False) as raw:
                vectors[k]={arm:raw[arm] for arm in ('stock','mode','protected') if arm in raw.files}
    matrix=np.concatenate([vectors[s]['stock'] for s in feats['training']]).astype(np.float64)
    mu=matrix.mean(axis=0); sd=np.maximum(.1,matrix.std(axis=0))
    def seq(tok,arm):
        sample=vectors[tok['speaker']][arm][extract(tok)]
        return sample if arm=='mode' else np.clip((sample-mu)/sd,-4,4)
    def distance(q,r,arm):
        if arm=='duration':
            a,b=(float(q[k]-q[j])/(r[k]-r[j]) for k,j in [('end','start'),('trip_end','trip_start')])
            return .5*(abs(np.log(a))+abs(np.log(b)))
        if arm=='mode':
            return np.mean(seq(q,'mode')!=seq(r,'mode'))
        sq=np.square(seq(q,arm)-seq(r,'stock'))
        return np.mean(np.sqrt(np.mean(sq,axis=1)))
    out=[]
    for triple in ann['trials'][POOL]:
        x,a,b=(tokens[key] for key in triple)
        row={'x':triple[0],'a':triple[1],'b':triple[2],'speaker':x['speaker']}
        for arm in ('stock','protected','mode','duration'):
            da,db=distance(x,a,arm),distance(x,b,arm)
            row[arm]=dict(a=float(da),b=float(db),score=0.5 if da==db else float(da<db))
        out.append(row)
    print('rows',len(out))
    summary={}
    for arm in ('stock','protected','mode','duration'):
        by=defaultdict(list)
        for row in out:by[row['speaker']].append(row[arm]['score'])
        ss=np.array([np.mean(v) for k,v in sorted(by.items())])
        summary[arm]={'macro':ss.mean(),'pooled':np.mean([r[arm]['score'] for r in out]),'per_speaker':ss.tolist()}
    print(json.dumps(summary,indent=2))
    return dict(feature_registry=feature_pin,annotation_sha256=sha(CODE/'annotations.json'),summary=summary,rows=out)

if __name__=='__main__':
    pin='b889c47dc54209e4dc1202543add8d9f900bb9ed8d49d8b1d4d47a7cff7f6b24'
    scored=fixed_json(BASE/'result.json',pin)
    ind=run(scored['features_sha256'])
    reference=scored['pools'][POOL]['rows']
    comparisons={name:[] for name in ind['summary']};decisions=0
    for row,can in zip(ind['rows'],reference,strict=True):
        assert all(row[k]==can[k] for k in ('x','a','b','speaker'))
        for arm in ind['summary']:
            aa,bb=can['distances'][arm]
            comparisons[arm].extend([abs(row[arm]['a']-aa),abs(row[arm]['b']-bb)])
            decisions+=row[arm]['score']==can['scores'][arm]
    deviations={name:max(values) for name,values in comparisons.items()}
    assert decisions==4*len(reference)==964 and max(deviations.values())<1e-6
    del ind['rows']
    ind.update(sealed_score_sha256=pin,primary_rows=len(reference),decisions_matching=decisions,
               distances_verified=sum(len(v) for v in comparisons.values()),max_absolute_distance_difference_by_arm=deviations,
               audit_source_sha256=sha(Path(__file__)))
    print('audit',decisions,deviations)
    (BASE/'independent-audit.json').write_text(json.dumps(ind,indent=2,allow_nan=False)+'\n')
