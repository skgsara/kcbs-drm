"""Independently verify all fixed-origin scores and every reference-window rank."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
WORK=ROOT/'work/dec02-spectrum/nov19-received-period'
OUT=WORK/'fixed-clock'


def sha(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def read(p):return json.loads(p.read_bytes())


def load(p):
    with np.load(p,allow_pickle=False) as z:return {k:z[k] for k in z.files}


def windows(q,r,pos):
    n=len(q['valid'])
    d=np.arange(n)
    row=q['valid']
    support=q['mask']
    group=[]
    qr=q['rhythm'][row].copy()
    qr-=qr.mean(axis=0)
    qnorm=np.sqrt(np.sum(qr**2,axis=0))
    for i in range(0,len(pos),128):
        ind=pos[i:i+128,None]+d
        ref=r['rhythm'][ind[:,row]]
        ref-=ref.mean(axis=1,keepdims=True)
        norm=np.sqrt(np.sum(ref**2,axis=1))*qnorm
        dot=np.sum(ref*qr,axis=1)
        cr=np.divide(dot,norm,out=np.zeros_like(dot),where=norm>1e-8).mean(axis=1)
        ratio=np.maximum(r['hz'][ind[:,support]],1)/q['hz'][support]
        pitch=np.mean(np.exp(-.5*(1200*np.log2(ratio)/75)**2)*r['mask'][ind[:,support]],axis=1)
        group.append((cr+pitch)/2 if support.sum()>=30 else cr)
    return np.concatenate(group)


def main():
    receipt=read(OUT/'result.json')['results']
    source=read(OUT/'queries.json')['sources']
    references=read(WORK/'references.json')['sources']
    all_shuffles=[]
    result={}
    for index,(name,rec) in enumerate(source.items()):
        q=load(OUT/name/'query.npz')
        assert np.array_equal(q['valid'],np.array([q['observed'][i-5:i+3].all() if i>=5 and i+3<=len(q['valid']) else False
                                                  for i in range(len(q['valid']))]))
        assert np.all(q['observed'][q['mask']]) and q['observed'].sum()==rec['received']
        n=len(q['observed']);dst=rec['reference_start_word'];expected=receipt[name]
        ref=load(WORK/'reference'/references[name]['file'])
        fixed=windows(q,ref,np.array([dst]))[0]
        np.testing.assert_allclose(fixed,expected['fixed_score'],rtol=0,atol=2e-12)
        rank={}
        for other in source:
            r=load(WORK/'reference'/references[other]['file'])
            measured=windows(q,r,np.arange(len(r['hz'])-n+1))
            # Exclude fragile comparisons to the same placement via roundoff.
            better=(measured > fixed+1e-10).sum()
            tied=(abs(measured-fixed)<=1e-10).sum()
            assert better+tied==expected['ranks'][other]['at_least_fixed']
            assert int(measured.argmax())==expected['ranks'][other]['argmax']
            rank[other]=dict(better=int(better),equal=int(tied),origins=len(measured))
        rng=np.random.default_rng(2026120361+index)
        blocks=np.arange(n//20)
        null=[]
        while len(null)<99:
            order=rng.permutation(blocks)
            if np.array_equal(order,blocks):continue
            indices=(order[:,None]*20+np.arange(20)).ravel()
            trial={k:v[indices] for k,v in q.items()}
            null.append(float(windows(trial,ref,np.array([dst]))[0]))
        np.testing.assert_allclose(null,expected['fixed_null'],rtol=0,atol=2e-12)
        all_shuffles.append(null)
        # Count audible inliers directly from the period of the published tone.
        t=dst+np.arange(n)
        keep=q['mask']&q['audible_reliable']
        for d in (-250,0,250):keep&=ref['mask'][t+d]
        for d in (-250,0,250):
            hits=np.sum(np.abs(12*np.log2(q['audible_hz'][keep]/ref['hz'][t[keep]+d]))<=1.)
            assert hits==expected['audible'][str(d)]['within_semitone']
            assert keep.sum()==expected['audible'][str(d)]['eligible']
        for kind,info in rec['waves'].items():
            p=OUT/info['file']
            assert sha(p)==info['sha256']
            rate,v=wavfile.read(p)
            assert rate==32000 and len(v)==n*640 and v.dtype==np.int16
            assert not np.any(v.reshape(n,640)[~q['observed']])
            if expected['fixed_pass']:
                assert sha(HERE/(name+'-'+kind+'.wav'))==sha(p)
        result[name]=dict(native_extent_words=n,reference_ranks=rank,shuffles_checked=len(null),
                          signed_pitch_comparisons_checked=3,observed_words=int(q['observed'].sum()))
    null=np.max(all_shuffles,axis=0)
    for r in receipt.values():
        assert (1+np.count_nonzero(null>=r['fixed_score']))/100==r['global_p']
    out=dict(result_sha256=sha(OUT/'result.json'),query_sha256=sha(OUT/'queries.json'),code_sha256=sha(Path(__file__)),
             conditions=result,two_source_family_shuffles_verified=len(null))
    with (OUT/'verification.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')


if __name__=='__main__':main()
