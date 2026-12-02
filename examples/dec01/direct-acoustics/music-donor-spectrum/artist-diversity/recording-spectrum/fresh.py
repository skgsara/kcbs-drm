"""Register eight new artists and encode their authored EVS controls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare_artists import WORK, digest, encode, write
from fma_source import download, eligible_tracks

OUT=WORK/'recording-spectrum'


def select():
    out=OUT/'registration.json'
    if out.exists():
        raise FileExistsError(out)
    metadata,pool=eligible_tracks(WORK/'tracks.csv')
    old=json.loads((HERE.parent/'artists.json').read_bytes())
    if metadata!=old['metadata_tracks_sha256']:
        raise ValueError('FMA source metadata diverged')
    used={r['artist_id'] for r in old['registry']}
    used_before=len(used)
    order={'test':0,'validation':1,'training':2}
    selected=[]
    for genre in sorted({r['genre'] for r in pool}):
        candidates=[r for r in pool if r['genre']==genre and r['artist_id'] not in used]
        candidates.sort(key=lambda r:(order[r['split']],sha256(f"KCBS-FMA-3/{r['track_id']}".encode()).digest()))
        if candidates:
            chosen=candidates[0]
            selected.append(dict(chosen,role='new_test'))
            used.add(chosen['artist_id'])
    write(out,dict(protocol_sha256=digest(HERE/'protocol.md'),metadata_sha256=metadata,previous_artists=used_before,sources=selected))


def prepare():
    roster=json.loads((OUT/'registration.json').read_bytes())['sources']
    folder=OUT/'stock'
    folder.mkdir(exist_ok=False)
    staged=OUT/'native'
    staged.mkdir(exist_ok=False)
    result=[]
    for row in roster:
        sha=download(row,WORK/'audio')['sha256']
        receipt=encode(row,sha,folder)
        name=f"{row['track_id']:06d}.npz"
        with np.load(folder/name,allow_pickle=False) as z:
            words=z['words']
        np.savez_compressed(staged/name,words=words)
        result.append(dict(**receipt,native_sha256=digest(staged/name)))
    write(OUT/'sources.json',dict(registration_sha256=digest(OUT/'registration.json'),sources=result))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('select','prepare'))
    a=p.parse_args()
    if a.phase=='select':
        select()
    else:
        prepare()
