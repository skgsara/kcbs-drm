"""Seal single-receiver music candidates before opening the evaluation references."""
import argparse
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from anchor import HERE, runtime, render
import halfhop as h
from estimate_kcbs_speech import observed
from importlib.util import module_from_spec, spec_from_file_location
spec=spec_from_file_location("halfhop_phase_sources",HERE.parent/"forecast.py")
parent=module_from_spec(spec)
spec.loader.exec_module(parent)
sources=parent.sources

OUT=h.OUT/'bass-phase-origin'
SCRATCH=OUT/'sealed'
PEER_START=2634495205


def store(name,waves,grid,received,source,control):
    SCRATCH.mkdir(parents=True,exist_ok=True)
    np.testing.assert_array_equal(waves['current'],control)
    for v in waves.values(): assert not v[~received].any()
    path=SCRATCH/f'{name}.npz'
    np.savez_compressed(path,anchored=waves['anchored'],quadrature=waves['quadrature'],grid=grid,received=received)
    rec=dict(source=source,file=h.digest(path),words=len(grid),current_replayed_exact=True,
             first_native_word=int(grid[0]),received=int(received.sum()),
             rails={k:int(np.isin(v,[-32768,32767]).sum()) for k,v in waves.items()})
    h.write(SCRATCH/f'{name}.json',rec)
    print(name,rec,flush=True)


def regular(name,models):
    for k,c,w,src,length in sources():
        if k!=name: continue
        old=h.read(h.HERE/'forecasts.json')['forecasts'][name]
        with np.load(h.artist.checked(h.OUT/'forecasts'/old['file'],old['sha256'])) as z:
            control,grid,received=z['corrected'],z['coordinates'],z['received']
        waves={k:np.zeros_like(control) for k in ['current','anchored','quadrature']}
        cuts=np.r_[0,np.flatnonzero(np.diff(c)!=1)+1,len(c)]
        for a,b in zip(cuts[:-1],cuts[1:]):
            off=int(c[a]-grid[0])
            if off>=length:break
            n=min(b-a,length-off)
            # The native final run can outlast the scored solo timeline.
            # Render its natural chronology in full before cropping for comparison.
            part=render(w[a:b],c[a:b],models)
            for arm in waves:waves[arm][off:off+n]=part[arm][:n]
        store(name,waves,grid,received,src,control)
        return
    raise ValueError(name)


def peer(name,models):
    folder=h.OUT.parents[1]/'narrow-runtime'/name
    doc=h.read(folder/'report.json')
    q=folder/'radio/diversity/transport/direct-slots.npz'
    assert h.digest(q)==doc['music']['projection_sha256']
    coords,words=observed(q)
    starts=np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
    for a,b in zip(starts[:-1],starts[1:]):
        if coords[a]<=PEER_START and PEER_START+649<=coords[b-1]:
            part=render(words[a:b],coords[a:b],models)
            offset=PEER_START-int(coords[a])
            grid=np.arange(PEER_START,PEER_START+650)
            waves={k:v[offset:offset+650] for k,v in part.items()}
            item,=doc['music']['files']
            origin=item['first_native_tick']*20+item['first_slot']
            with sf.SoundFile(folder/item['file']) as f:
                f.seek((PEER_START-origin)*640)
                control=f.read(650*640,dtype='int16').reshape(-1,640)
            store(name,waves,grid,np.ones(650,bool),doc['iq_sha256'],control)
            return
    raise ValueError('missing the complete comparison run')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=['3205','duet','solo','member','edogawa'])
    a=p.parse_args()
    models=runtime.load_models()
    (peer if a.name in ('member','edogawa') else regular)(a.name,models)
