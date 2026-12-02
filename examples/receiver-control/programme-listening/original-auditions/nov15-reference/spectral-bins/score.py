"""Evaluate a fixed archive clock from native high-band frequency positions."""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal.windows import hann

from seal import FIELD,GSC,HERE,PIN,read,save,sha

FS=12000
N=480
FREQ=(np.arange(112,144)+.5)*25
BASIS=np.exp(-2j*np.pi*np.arange(N)[:,None]*FREQ/FS)*hann(N,sym=False)[:,None]


def wave(path,digest):
    if sha(path)!=digest:
        raise ValueError(f'Different reference: {path}')
    audio,rate=sf.read(path)
    if rate!=FS or audio.ndim!=1:
        raise ValueError('Expected sealed 12 kHz mono reference')
    return audio


def shares(audio,offset,words,bins):
    # Each word midpoint is exactly 120 samples after its start on the
    # 12 kHz clock. A forty millisecond spectral window extends 240 either side.
    start=np.rint(offset*FS+words*240+120-N/2).astype(np.int64)
    if start.min()<0 or start.max()+N>len(audio):
        raise ValueError('Incomplete reference support at registered offset')
    windows=np.lib.stride_tricks.sliding_window_view(audio,N)[start]
    power=abs(windows@BASIS)**2
    idx=(bins//16-7)*16
    group=power[np.arange(len(words))[:,None],idx[:,None]+np.arange(16)]
    total=group.sum(axis=1,keepdims=True)
    return np.divide(group,total,out=np.full_like(group,1/16),where=total>0)


def score(audio,offset,words,bins):
    values=shares(audio,offset,words,bins)
    order=np.arange(len(words))
    rank=bins%16
    selected=values[order,rank]
    other=(values.sum(axis=1)-selected)/15
    conv=[]
    for g in (7,8):
        rows=np.flatnonzero(bins//16==g)
        r=rank[rows]
        conv.append(np.array([values[rows,np.roll(r,i)].sum() for i in range(len(r))]))
    coupled=(conv[0][:,None]+conv[1])/len(words)
    if abs(selected.mean()-coupled[0,0])>1e-12:
        raise ValueError('Rotation origin failed to reproduce the observed ranking')
    count=int((coupled>=coupled[0,0]-1e-12).sum())
    return dict(words=len(words),group_sizes=[len(g) for g in conv],selected=float(selected.mean()),
                other=float(other.mean()),contrast=float((selected-other).mean()),rotations=coupled.size,
                at_least_observed=count,rotation_tail=count/coupled.size)


def panel(words,bins,a,b):
    keep=(words>=round(a*50))&(words<round(b*50))
    return words[keep],bins[keep]


def passes(result):
    return (result['words']>=60 and min(result['group_sizes'])>=12 and result['contrast']>0
            and result['rotation_tail']<=.025)


def main():
    sealed=read(HERE/'seal.json')
    if sealed['protocol']!=PIN or sha(HERE/'protocol.md')!=PIN or sha(HERE/'queries.npz')!=sealed['queries']:
        raise ValueError('Different radio query or protocol')
    with np.load(HERE/'queries.npz',allow_pickle=False) as z:
        queries={name:(z[name+'_local_words'],z[name+'_physical_bin']) for name in ('nov15','nov28')}
    amhash=read(GSC/'results.json')['fixed_am_reference_sha256']
    am=wave(FIELD/'simulcast-validation/comparison/6100.wav',amhash)
    clock=-5.26-326/12800
    positive={}
    for a,b in ((57,76),(95,114)):
        w,bins=panel(*queries['nov28'],a,b)
        matched=score(am,clock,w,bins)
        shift=score(am,clock+5,w,bins)
        positive[f'{a}-{b}']=dict(matched=matched,five_later=shift,
            passes=passes(matched) and matched['contrast']>shift['contrast'])
    reference=read(HERE.parent/'reference.json')['windows']
    wav={}
    for key in ('kst','utc'):
        p=reference[key]['mono']
        wav[key]=wave(FIELD/'original-nov15-reference'/p['file'],p['sha256'])
    hypotheses={}
    for name,a,b in [('first_half',0,98.4),('second_half',98.4,196.8),('whole',0,196.8)]:
        w,bins=panel(*queries['nov15'],a,b)
        matched=score(wav['kst'],84.75,w,bins)
        shift={str(d):score(wav['kst'],84.75+d,w,bins) for d in (-15,-5,5,15)}
        utc=score(wav['utc'],84.75,w,bins)
        margin=matched['contrast']-max(o['contrast'] for o in [*shift.values(),utc])
        hypotheses[name]=dict(range_s=[a,b],matched=matched,displaced=shift,utc_at_same_offset=utc,
                              minimum_contrast_advantage=margin,passes=passes(matched) and margin>=.003)
    valid=all(v['passes'] for v in positive.values())
    accepted=valid and all(hypotheses[k]['passes'] for k in ('first_half','second_half'))
    save(HERE/'results.json',dict(protocol=PIN,queries=sha(HERE/'seal.json'),scorer=sha(Path(__file__)),
        archive=sha(HERE.parent/'reference.json'),reference_pcm={k:reference[k]['mono']['sha256'] for k in wav},
        am_sha256=amhash,positive=positive,clock_seconds=84.75,nov15=hypotheses,
        positive_control_passes=valid,both_original_halves_pass=accepted))


if __name__=='__main__':
    main()
