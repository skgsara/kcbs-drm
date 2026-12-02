"""Observe stock predecessor lag and the successor adaptive excitation prior to filtering."""
from pathlib import Path
import subprocess

from inventory import HERE, FIELD, ROOT, sha, save
WORK=FIELD/"glottal-phase-continuity"
SRC=ROOT/"work/ref/evs/src/c-code"
PREFIX=r'''
#include <stdio.h>
#include <stdlib.h>
extern long frame;
static int phase_record(int relative) {
    static unsigned char targets[10000];
    static int loaded=0;
    if(!loaded) {
        FILE *f=fopen("targets.bin","rb"); if(!f) abort();
        size_t n=fread(targets,1,sizeof(targets),f); if(n!=3000) abort();
        fclose(f); loaded=1;
    }
    long i=frame+relative;
    return i>=0 && i<3000 && targets[i];
}
'''
A='pred_lt4( &exc[i_subfr], &exc[i_subfr], T0, T0_frac, L_SUBFR+1, inter4_2, L_INTERPOL2, PIT_UP_SAMP );'
A_TRACE=r'''
        if(phase_record(-1)) {
            FILE *out=fopen("adaptive.bin","ab"); if(!out) abort();
            int info[]={(int)frame,i_subfr,L_frame,T0,T0_frac};
            fwrite(info,sizeof(int),5,out); fwrite(exc+i_subfr,sizeof(float),64,out); fclose(out);
        }
'''
B='    imp_shape = (short)get_next_indice( st, 3 );'
B_TRACE=r'''
    if(phase_record(0) && i_subfr==0 && tc_subfr==TC_0_0) {
        FILE *out=fopen("lag.bin","ab"); if(!out) abort();
        int info[]={(int)frame,*T0,*T0_frac};
        fwrite(info,sizeof(int),3,out); fclose(out);
    }
'''
def main():
    WORK.mkdir(exist_ok=True,parents=True)
    edits={}
    for file,start,inject,before in (("dec_gen_voic.c",A,A_TRACE,False),("transition_dec.c",B,B_TRACE,True)):
        original=SRC/"lib_dec"/file
        source=original.read_text()
        assert source.count(start)==1
        target=WORK/file
        target.write_text(PREFIX+source.replace(start,inject+start if before else start+inject))
        edits[original]=target
    all_sources=sorted((SRC/"lib_com").glob("*.c"))+sorted((SRC/"lib_dec").glob("*.c"))
    cmd=["gcc","-O0","-std=gnu99","-fno-strict-aliasing",*["-I"+str(SRC/d) for d in ("lib_com","lib_dec","lib_enc")],
        *[str(edits.get(p,p)) for p in all_sources],"-lm","-o",str(WORK/"observer")]
    with (WORK/"build.log").open("w") as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    save(WORK/"build.json",dict(builder=sha(HERE/"build.py"),stock={p.name:sha(p) for p in edits},
                                observer={p.name:sha(q) for p,q in edits.items()}))
if __name__=="__main__":
    main()
