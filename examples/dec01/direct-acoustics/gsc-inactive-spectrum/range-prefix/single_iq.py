"""Recover the exact signed 2.0–2.4 kHz unit-shape contribution from one broadcast IQ file."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import wave

from audit_projection import rank_mod_p
from probe import HERE, engine, prefix, ranks, digest
from read import read
sys.path.insert(0,str(HERE.parent/'next-band'))
from stock import ROOT, build


def run(iq,out,dream,rate):
    # Only the public table generator and the fixed index arithmetic accompany the input signal.
    table=build()[3]
    fn=engine()
    out.mkdir(parents=True,exist_ok=False)
    rx=out/'receiver'
    command=[sys.executable,'-B',ROOT/'scripts/receive_drm_iq.py',iq,rx,'--dream',dream]
    if rate is not None:
        command+=['--sample-rate',str(rate)]
    with (out/'receiver.log').open('wb') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    report=json.loads((rx/'report.json').read_bytes())
    q=report.get('diversity',{}).get('direct_slots') or report['direct_slots']
    source=rx/q['file']
    with np.load(source,allow_pickle=False) as z:
        w,m=z['direct_octets'].reshape(-1,33),z['direct_octet_mask'].reshape(-1,33)
        ticks=z['ticks'].astype(np.int64)
        coords=(20*ticks[:,None]+np.arange(20)).ravel()
    stage=read(w,m)
    wanted=stage['start']==98
    rs,low,mask,sign,flags=prefix(w,m,stage['start'][wanted],stage['row'][wanted],fn)[98]
    anchors=[];ids=[]
    cases={}
    for i,r in enumerate(rs):
        possible,fb=ranks(flags[i,1],low[i,3],mask[i,3],4,2736)
        lead=int(sign[i,3])
        # The retained mask always supplies the group-five sign unless that trailer octet was erased.
        if lead<0:
            continue
        key=(lead,possible.astype('<i2').tobytes())
        if key not in cases:
            raw=table[lead,possible].astype(np.int64)
            mean_square=(raw*raw).sum(axis=1)
            augmented=np.column_stack([raw,mean_square==3,mean_square==5,mean_square==9])
            # Each augmented row has norm <= sqrt(10). A square minor has at
            # most 19 rows. The product of these primes exceeds its Hadamard bound.
            before=rank_mod_p(raw)
            after=rank_mod_p(augmented)
            if min(augmented.shape)>18:
                before=max(before,rank_mod_p(raw,1000000007))
                after=max(after,rank_mod_p(augmented,1000000007))
            if before!=after:
                anchor=None
            else:
                unit=raw/np.sqrt(mean_square[:,None])
                v=np.linalg.lstsq(unit,np.ones(len(unit)),rcond=None)[0]
                anchor=v/(v@v)
                assert np.max(abs(unit@anchor-anchor@anchor))<1e-9
            cases[key]=anchor
        anchor=cases[key]
        if anchor is not None:
            ids.append(coords[r]);anchors.append(anchor)
    ids=np.asarray(ids,np.int64)
    basis=np.sqrt(2/256)*np.cos(np.pi*(np.arange(80,96)+.5)[:,None]*(np.arange(256)+.5)/256)
    values=np.asarray(anchors,dtype=float).reshape(-1,16)
    fields=out/'affine.npz'
    np.savez_compressed(fields,native=ids,common_unit_projection=values,bin_centers_hz=25*(np.arange(80,96)+.5))
    runs=np.split(coords,np.flatnonzero(np.diff(coords)!=1)+1) if len(coords) else []
    wavs=[]
    for i,run in enumerate(runs,1):
        path=out/('exact-unit-shape.wav' if len(runs)==1 else f'exact-unit-shape-{i:03}.wav')
        with wave.open(str(path),'wb') as dest:
            dest.setparams((1,2,12800,0,'NONE','not compressed'))
            for begin in range(0,len(run),2500):
                words=run[begin:begin+2500]
                first,last=np.searchsorted(ids,[words[0],words[-1]+1])
                rendered=np.rint((values[first:last]@basis)*(.8*32767))
                assert np.all(abs(rendered)<32768)
                samples=np.zeros((len(words),256),'<i2')
                samples[ids[first:last]-words[0]]=rendered.astype('<i2')
                dest.writeframesraw(samples.tobytes())
        wavs.append(dict(file=path.name,sha256=digest(path),samples=len(run)*256,first_native=int(run[0])))
    result=dict(source_sha256=digest(iq),source_projection=digest(source),complete_audio_words=report['audio']['supplied_words'],
                pairs=report['consumed_sample_pairs'],layout_words=int(wanted.sum()),bounded_prefix_words=len(rs),
                exact_shape_words=len(ids),native_origin=int(coords[0]) if len(coords) else None,
                archive=fields.name,archive_sha256=digest(fields),unit_waveforms=wavs)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--sample-rate',type=int)
    p.add_argument('--dream',type=Path,default=ROOT/'work/dream-clear-control/dream')
    a=p.parse_args()
    run(a.iq.resolve(),a.out.resolve(),a.dream.resolve(),a.sample_rate)
