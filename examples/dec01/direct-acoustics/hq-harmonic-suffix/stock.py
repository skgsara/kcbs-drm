"""Observe positions, lag selectors and gain in an authored low-rate HQ harmonic stream."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'examples/nov28/hq-neighbors/stock'))
from proof import tonal_input, encoder_command

LAG='lagIndices[sb] = (short)get_next_indice( st, bits_lagIndices_mode0_Har[sb]);'
GAIN='g = (float)pow( 10.0f, gain_table_SWB_BWE[imin] );'


def sha(file):
    with file.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def main(dst):
    dst=dst.resolve();dst.mkdir(parents=True,exist_ok=False)
    src=ROOT/'work/ref/evs/src/c-code'
    tool=ROOT/'work/evs_gcc_independent'
    original=src/'lib_dec/swb_bwe_dec_lr.c'
    text=original.read_text()
    assert text.count(LAG)==text.count(GAIN)==1
    probe=dst/original.name
    lines=text.replace(LAG,LAG+'\n            fprintf(stderr,"L %ld %d %d %d\\n",frame,st->next_bit_pos,sb,lagIndices[sb]);')
    lines=lines.replace(GAIN,GAIN+'\n        fprintf(stderr,"G %ld %d %d %a\\n",frame,st->next_bit_pos,imin,(double)g);')
    probe.write_text('#include <stdio.h>\nextern long frame;\n'+lines)
    files=sorted((src/'lib_com').glob('*.c'))+sorted((src/'lib_dec').glob('*.c'))
    binary=dst/'observer'
    argv=['gcc','-O0','-std=gnu99','-fno-strict-aliasing',*['-I'+str(src/p) for p in ('lib_com','lib_dec','lib_enc')],
          *[str(probe if p==original else p) for p in files],'-lm','-o',str(binary)]
    with (dst/'build.log').open('w') as log:
        subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,check=True)
    _,tone=tonal_input(ROOT)
    pcm=dst/'authored.s16';pcm.write_bytes(tone)
    stream=dst/'authored.192'
    with (dst/'encode.log').open('w') as log:
        subprocess.run(encoder_command(tool/'EVS_cod',pcm,stream),stdout=log,stderr=subprocess.STDOUT,check=True)
    assert sha(stream)=='9b57f161b64acdcb86bc3061fdcb803c6b576c03189fec0fb455ae520103c345'
    for dec,name in [(tool/'EVS_dec','stock'),(binary,'observed')]:
        with (dst/(name+'.log')).open('w') as log:
            subprocess.run([dec,'-q','-no_delay_cmp','32',stream,dst/(name+'.s16')],stdout=log,stderr=subprocess.STDOUT,check=True)
    if sha(dst/'observed.s16')!=sha(dst/'stock.s16'):raise ValueError('Observer changed stock output')
    traces={}
    for line in (dst/'observed.log').read_text().splitlines():
        if line.startswith('L ') or line.startswith('G '):
            typ,num,pos,*value=line.split()
            table=traces.setdefault(int(num),[])
            table.append([typ,int(pos),*value])
    raw=np.fromfile(stream,'<u2').reshape(-1,266)
    assert np.all(raw[:,0]==0x6b21) and np.all(raw[:,1]==264)
    bits=raw[:,2:]==0x81
    words=np.packbits(bits,axis=1)
    f9=np.flatnonzero(words[:,0]==0xf9)
    if not len(f9) or not set(map(int,f9)).issubset(traces):
        raise ValueError('Missing authored F9')
    table={}
    matches=0
    for i in f9:
        a,b,c=traces[i]
        assert a[0]==b[0]=='L' and a[2]=='0' and b[2]=='1' and c[0]=='G'
        locations=(a[1]-1,b[1]-1,c[1]-2,c[1])
        indices=(int(a[3]),int(b[3]),int(c[2]))
        decoded=(int(bits[i,a[1]-1]),int(bits[i,b[1]-1]),2*int(bits[i,c[1]-2])+int(bits[i,c[1]-1]))
        if indices!=decoded:raise ValueError('Observer indices differ from authored word bits')
        gain=float.fromhex(c[3])
        key=','.join(map(str,locations))
        row=table.setdefault(key,dict(frames=0,gain_by_index={},lag_pairs={}))
        row['frames']+=1
        row['gain_by_index'][str(indices[2])]=gain
        pair=str(indices[:2])
        row['lag_pairs'][pair]=row['lag_pairs'].get(pair,0)+1
        matches+=1
    r=dict(authored_g192_sha256=sha(stream),stock_source_sha256=sha(original),probe_sha256=sha(probe),
           authored_source_pcm_sha256=sha(pcm),signed_stock_and_observed_sha256=sha(dst/'stock.s16'),
           stock_frame_count=len(words),f9_frames=len(f9),observed_harmonic_bwe_frames=len(traces),
           all_f9_indices_match_authored_word=bool(matches==len(f9)),geometry=table)
    with (dst/'stock.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__);ap.add_argument('fresh_work',type=Path)
    main(ap.parse_args().fresh_work)
