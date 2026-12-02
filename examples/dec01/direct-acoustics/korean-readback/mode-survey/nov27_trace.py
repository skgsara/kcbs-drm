"""Compare received November 27 headers with stock state on the contributor's historical replay."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from survey import BANDS, CORE_NAME, NOV27, ROOT, STOCK, WORK, checked, decode_header, digest, direct, read, stock_signalling_table


def run(work):
    archive=ROOT/'examples/nov27'
    pin=read(archive/'replay.json')
    metadata=pin['streams']['programme']
    stream=checked(archive/'programme.192.gz',metadata['compressed_sha256'])
    ledger=checked(archive/'frames.csv',pin['frames_csv_sha256'])
    with ledger.open() as f:
        frames=list(csv.DictReader(f))
    coords=[(3*int(r['counter'])+int(r['phase']))*20+4*int(r['cycle'])+int(r['position'])-1 for r in frames]
    if len(frames)!=1500 or len(set(coords))!=1500:
        raise ValueError('Bad historical slot ledger')
    projected={}
    for freq in ['3205','6140']:
        first,times,_=direct(NOV27/('rf-'+freq)/'transport/direct-slots.npz')
        projected[freq]=dict(zip(times,first))
    table=stock_signalling_table()
    result={}
    with TemporaryDirectory(dir=work) as folder:
        temp=Path(folder)
        g192=temp/'programme.192'
        g192.write_bytes(gzip.decompress(stream.read_bytes()))
        checked(g192,metadata['g192_sha256'])
        for rate in (16,32):
            raw=temp/'trace.pcm'
            log=subprocess.run([work/'EVS_dec_trace','-q','-no_delay_cmp',str(rate),g192,raw],check=True,
                               stdout=subprocess.DEVNULL,stderr=subprocess.PIPE).stderr
            subprocess.run([STOCK,'-q','-no_delay_cmp',str(rate),g192,temp/'stock.pcm'],check=True,capture_output=True)
            pcm=digest(raw)
            checked(temp/'stock.pcm',pcm)
            if rate==16:
                checked(raw,metadata['pcm_sha256'])
            states=re.findall(rb'^BWTRACE (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$',log,re.M)
            if len(states)!=len(frames):
                raise ValueError('Incomplete decoder trace')
            entry={}
            for freq,data in projected.items():
                tally=Counter()
                supported=Counter()
                for r,coord,state in zip(frames,coords,states):
                    if coord not in data or r['source']=='erasure':
                        continue
                    band,core,_,_=decode_header(int(data[coord]),table)
                    bw,core_id,bfi,_,_,bps=map(int,state)
                    tally['matching_header_and_stock_state' if band==BANDS[bw] and core==CORE_NAME[core_id] and not bfi and bps==13200 else 'disagreeing_or_bad']+=1
                    supported[r['source']]+=1
                entry[freq]=dict(counts=dict(tally),contributor_ledger_source=dict(supported))
            result[str(rate)+' kHz output']=dict(traced_and_stock_pcm_sha256=pcm,per_receiver=entry)
    return dict(stock_decoder_sha256=digest(STOCK),official_archive_sha256=read(work/'build.json')['etsi_archive_sha256'],
                historical_g192_sha256=metadata['g192_sha256'],ledger_sha256=digest(ledger),
                expected_frames=1500,historical_supplied=1150,historical_erased=350,output_rates=result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--work',type=Path,default=WORK)
    a=p.parse_args()
    a.output.write_text(json.dumps(run(a.work),indent=2)+'\n')
