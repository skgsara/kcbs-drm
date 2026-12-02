"""Select previously unused CC artists by registry alone, then encode fixed public performances."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import runtime as r
sys.path.insert(0,str(r.PREV))
import prepare_artists as authored
from fma_source import download, eligible_tracks

PIN='d8e8dd59e93646e3ec03ca94035f4a23ce58921733bb6e89cf0138f43eebb502'
W=r.WORK/'physical-switch'

def select():
    r.checked(HERE/'protocol.md',PIN)
    metadata,pool=eligible_tracks(r.ART/'tracks.csv')
    old=json.loads((r.PREV/'artists.json').read_bytes())
    previous=r.read(r.ART/'recording-spectrum/sources.json',r.NEW)['sources']
    if metadata!=old['metadata_tracks_sha256']:
        raise ValueError('Different FMA metadata')
    used={a['artist_id'] for a in old['registry']+previous}
    if len(used)!=135:
        raise ValueError('Unexpected number of previously enrolled artists')
    priority={'test':0,'validation':1,'training':2}
    picks=[]
    for genre in sorted({q['genre'] for q in pool}):
        ordered=sorted((t for t in pool if t['genre']==genre),key=lambda t:(priority[t['split']],sha256(f"KCBS-FMA-PHYSICAL-SWITCH-1/{t['track_id']}".encode()).digest()))
        added=0
        for row in ordered:
            if row['artist_id'] in used:
                continue
            picks.append(dict(row,role='fresh_physical_switch'))
            used.add(row['artist_id'])
            added+=1
            if added==2:
                break
    W.mkdir(exist_ok=True,parents=True)
    r.write(W/'registered.json',dict(protocol_sha256=PIN,tracks_metadata_sha256=metadata,previous_artists=135,sources=picks))

def prepare():
    r.checked(HERE/'protocol.md',PIN)
    table=json.loads((W/'registered.json').read_bytes())
    if table['protocol_sha256']!=PIN:
        raise ValueError('Invalid roster registration')
    for child in ('audio','encoded','native'):
        (W/child).mkdir(exist_ok=True)
    authored.WORK=W
    def one(row):
        pin=download(row,W/'audio')['sha256']
        entry=authored.encode(row,pin,W/'encoded')
        name=f"{row['track_id']:06d}.npz"
        with np.load(r.checked(W/'encoded'/name,entry['track_sha256']),allow_pickle=False) as z:
            words=z['words']
        with (W/'native'/name).open('wb') as out:
            np.savez_compressed(out,words=words)
        return dict(**entry,native_sha256=r.digest(W/'native'/name))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(one,table['sources']))
    r.write(W/'sources.json',dict(protocol_sha256=PIN,registration_sha256=r.digest(W/'registered.json'),sources=rows))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['select','prepare'])
    {'select':select,'prepare':prepare}[p.parse_args().action]()
