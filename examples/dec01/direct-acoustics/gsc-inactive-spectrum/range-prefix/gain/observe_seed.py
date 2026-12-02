"""Observe the actual good-frame noise seed in stock EVS, preserving all decoded PCM."""
import json
from pathlib import Path
import subprocess
import sys

from bound import HERE,OUT,PREFIX,digest
sys.path.insert(0,str(PREFIX.parent/'next-band'))
from stock import SRC,ROOT,KNOWN,file_map


def build():
    folder=OUT/'seed-stock'
    folder.mkdir(parents=True,exist_ok=True)
    original=(SRC/'lib_dec/gs_dec.c').read_text()
    anchor='            st->seed_tcx = seed_init;\n        }'
    assert original.count(anchor)==1
    src=original.replace(anchor,anchor+'''
        if (st->total_brate==13200 && st->bwidth==SWB && coder_type==INACTIVE) {
            fprintf(stderr,"S %d %u %d %d %d\\n",gsc_frame,(unsigned short)st->seed_tcx,
                st->last_coder_type!=AUDIO && st->last_coder_type!=UNVOICED,
                st->ber_occured_in_pvq, Diff_len);
        }''')
    (folder/'gs_dec.c').write_text('extern int gsc_frame;\n'+src)
    cache=ROOT/'work/dec01-iq/observed-acoustics/gsc/src'
    flags=['-std=gnu99','-O0','-fno-strict-aliasing',*['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]]
    objs=[]
    for part in ('lib_com','lib_dec'):
        for f in sorted((SRC/part).glob('*.c')):
            cached=cache/part/f.name
            obj=cache/'build'/(f.stem+'.o')
            if f.name=='gs_dec.c' or not cached.exists() or not obj.exists() or digest(f)!=digest(cached):
                obj=folder/(f.stem+'.o')
                subprocess.run(['gcc',*flags,'-c',folder/f.name if f.name=='gs_dec.c' else f,'-o',obj],check=True)
            objs.append(obj)
    subprocess.run(['gcc',*flags,*objs,PREFIX.parent.parent/'gsc-excitation/frame.c',
                    '-Wl,--wrap=read_indices','-lm','-o',folder/'observe'],check=True)
    return folder


def run():
    folder=build()
    rec={}
    for name in KNOWN:
        stream,pcm,opts=file_map(name)
        audio=folder/(name+'.pcm')
        trace=folder/(name+'.trace')
        with trace.open('wb') as log:
            subprocess.run([folder/'observe','-q',*opts,stream,audio],stderr=log,stdout=subprocess.DEVNULL,check=True)
        assert digest(pcm)==digest(audio),name
        rec[name]=dict(trace=digest(trace),pcm=digest(audio),input=digest(stream))
    meta=dict(program_sha256=digest(Path(__file__)),binary=digest(folder/'observe'),sources=rec)
    (HERE/'observed-seeds.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    run()
