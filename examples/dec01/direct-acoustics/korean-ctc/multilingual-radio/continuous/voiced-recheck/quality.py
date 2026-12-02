"""Compare both fixed pitch treatments against the same frozen sideband-weighted AM."""
from pathlib import Path

import numpy as np
from pystoi import stoi

from recognize import HERE, OUT, SEALS, WINDOWS, WORK, raw, strong
from read_continuous import AM, DRM
from coverage import align

PIN = '6da44c39b28bf383084897850dca0e90718f3f217f5bf7f78ff747fb53c179e0'


def run():
    raw.checked(HERE/'quality-protocol.md',PIN)
    seals = {k:raw.digest(WORK/f'{k}-hypotheses.json') for k in ('voiced','selected','baseline')}
    source = raw.FIELD/'broadcast-prosody'
    inputs = {'untreated':(DRM,strong.SOURCE)}
    for name,(manifest,expected) in SEALS.items():
        arms = strong.read(raw.checked(source/manifest,expected))['files']['nov28']['arms']
        for arm, record in arms.items():
            inputs[name+'-'+arm] = (source/f'nov28-{name}-{arm}.wav',record['sha256'])
    am = np.load(raw.checked(AM,raw.AM),allow_pickle=False)
    anchors = strong.read(OUT/'waveform.json')['panels']
    intervals = (*WINDOWS,(54,57),(76,95),(57,76),(95,114))
    tile_intervals = [(x,x+6) for a,b in WINDOWS for x in range(a,b-5,6)]
    assert len(tile_intervals)==13
    output = {}
    for name,(p,pin) in inputs.items():
        wave = strong.waveform(p,pin)
        panels, tiles = {},{}
        for a,b in dict.fromkeys([*intervals,*tile_intervals]):
            key = f'{a}-{b}'
            x = wave[32000*a:32000*b]
            ref = align(am,a,b)
            np.random.seed(20261203)
            matched = float(stoi(ref,x,32000,extended=True))
            if (a,b) in intervals:
                shift = 3 if b-a==6 else 5
                panels[key] = dict(matched=matched,displaced=float(stoi(np.roll(ref,shift*32000),x,32000,extended=True)))
                if name=='untreated' and abs(matched-anchors[key]['matched'])>1e-9:
                    raise ValueError(f'Changed original waveform or reference: {key}')
            if (a,b) in tile_intervals:
                tiles[key] = matched
        output[name] = dict(waveform=pin,panels=panels,tiles=tiles,tiles_reaching_060=sum(v>=.60 for v in tiles.values()))
    strong.save(WORK/'quality.json',dict(protocol=PIN,code=raw.digest(Path(__file__)),word_hypotheses=seals,
                  sideband_reference=raw.AM,prior_waveform_receipt=raw.digest(OUT/'waveform.json'),comparisons=output))


if __name__=='__main__':
    run()
