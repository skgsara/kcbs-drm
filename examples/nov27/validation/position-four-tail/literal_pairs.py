"""Compare the fourth-position tail with already published source pairs at fixed addresses."""
import argparse
import csv
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from project_evs_group import checked_units

COLUMNS = (30,31,32)    # word columns, including the leading mode
ADDRESSES = (136,267,398,529,660)


def identity(path):
    return sha256(path.read_bytes()).hexdigest()


def selected_source_octets(path):
    raw=path.read_bytes()
    if path.suffix=='.gz':
        raw=decompress(raw)
    offset=0
    output=[]
    while offset<len(raw):
        sync,n=struct.unpack_from('<HH',raw,offset)
        offset+=4
        if sync not in (0x6b20,0x6b21) or n not in (0,264) or offset+2*n>len(raw):
            raise ValueError('invalid G.192 framing')
        if sync==0x6b21 and n==264:
            # Select just the disputed fixed octet and its two ordinary direct neighbors.
            bits=np.frombuffer(raw,'<u2',24,offset+16*COLUMNS[0])
            if not np.isin(bits,(0x7f,0x81)).all():
                raise ValueError('invalid G.192 bits at selected columns')
            output.append(np.packbits(bits==0x81))
        else:
            output.append(None)
        offset+=2*n
    return output


def comparisons(pairs):
    same=np.zeros(3,int)
    n=0
    for unit,cycle,source in pairs:
        p=ADDRESSES[cycle]
        physical=np.frombuffer(unit,np.uint8,3,p-1)
        same+=physical==source
        n+=1
    return dict(compared=n,matching=dict(zip(('left_direct','candidate','right_direct'),map(int,same),strict=True)))


def historical():
    study=ROOT/'examples/nov27'
    stream=study/'programme.192.gz'
    ledger=study/'frames.csv'
    with ledger.open(newline='') as table:
        slots=list(zip(csv.DictReader(table),selected_source_octets(stream),strict=True))
    selected={}
    counts={}
    for row,source in slots:
        if row['position']!='4':
            continue
        label=row['source']
        counts[label]=counts.get(label,0)+1
        if label=='erasure':
            assert source is None
            continue
        if label!='inferred' or source is None:
            raise ValueError('published fourth-position evidence changed')
        selected[(int(row['counter']),int(row['phase']),int(row['cycle']))]=source
    receivers={}
    for freq in ('3205','6140'):
        path=ROOT/'work/dec01-iq/nov27-research'/('rf-'+freq)/'transport/data_units.npz'
        received={(c,p):u for c,p,u in checked_units(path)}
        pairs=[(received[(c,p)],k,v) for (c,p,k),v in selected.items() if (c,p) in received]
        receivers[freq]=dict(unit_archive_sha256=identity(path),**comparisons(pairs))
    return dict(stream_sha256=identity(stream),ledger_sha256=identity(ledger),position_four_ledger=counts,receivers=receivers)


def authored_clear():
    folder=ROOT/'examples/receiver-control/fixture'
    path=folder/'sender-msc.bin.gz'
    src=folder/'sender.192.gz'
    packets=np.frombuffer(decompress(path.read_bytes()),np.uint8).reshape(-1,4,182)
    units=packets[:,:,1:-2].copy().reshape(-1,716)
    source=selected_source_octets(src)
    if 20*len(units)!=len(source):
        raise ValueError('declared-clear sender sources differ in length')
    return dict(sender_units_sha256=identity(path),source_sha256=identity(src),
                **comparisons((u,k,source[20*j+4*k+3]) for j,u in enumerate(units) for k in range(5)))


def authored_filler():
    root=ROOT/'work/dec01-iq'
    folder=root/'vowel-rf-1'
    pinned=json.loads((ROOT/'examples/dec01/direct-acoustics/vowel-rf/result.json').read_bytes())
    source=[]
    hashes=[]
    for voice in pinned['sender']['source_voices']:
        if voice['train']:
            continue
        path=folder/('voice-%02d'%voice['voice'])/'encoded.192'
        if identity(path)!=voice['encoded_sha256']:
            raise ValueError('authored source hash mismatch')
        source.extend(selected_source_octets(path))
        hashes.append(identity(path))
    scores={}
    for tag,w in [('original','vowel-rf-1'),('other_filler','vowel-rf-opposite')]:
        path=root/w/'rx/transport/data_units.npz'
        pairs=[]
        for count,phase,unit in checked_units(path):
            index=60*(count-1300000)+20*phase
            if 0<=index and index+20<=len(source):
                pairs.extend((unit,k,source[index+4*k+3]) for k in range(5))
        scores[tag]=dict(unit_archive_sha256=identity(path),**comparisons(pairs))
    return dict(open_encoder_hashes=hashes,receivers=scores)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    out=p.parse_args().output
    result=dict(word_columns=COLUMNS,fourth_position_candidate_data_unit_offsets=ADDRESSES,
                historical_reconstruction=historical(),authored_clear_service=authored_clear(),
                authored_variable_filler=authored_filler(),scorer_sha256=identity(Path(__file__)))
    with out.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
