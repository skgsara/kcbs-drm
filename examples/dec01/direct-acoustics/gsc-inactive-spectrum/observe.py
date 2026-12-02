"""Build a passive observer of the stock INACTIVE vector allocation and range state."""
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
SRC=ROOT/'work/ref/evs/src/c-code'
WORK=ROOT/'work/dec02-spectrum/gsc-inactive-spectrum'


def sub(text,old,new):
    assert text.count(old)==1
    return text.replace(old,new)


def main(gain=False):
    build=WORK/('gain-build' if gain else 'build')
    build.mkdir(parents=True,exist_ok=True)
    gs=(SRC/'lib_dec/gs_dec.c').read_text()
    anchor='        pvq_core_dec( st, gsc_sfm_start,'
    gs=sub(gs,anchor,'''        watch=st->total_brate==13200 && st->bwidth==SWB && coder_type==INACTIVE;
        if(watch) {
            fprintf(stderr,"B %d %d %d %d %d",gsc_frame,st->next_bit_pos,bit,nb_subbands,Diff_len);
            for(int b=0;b<nb_subbands;b++) fprintf(stderr," %d %d",max_ener_band[b],bits_per_bands[b]);
            fputc('\\n',stderr);
        }
'''+anchor)
    anchor='        mvr2r( exc_diffQ, st->Last_GSC_spectrum, L_FRAME );'
    gs=sub(gs,anchor,anchor+'''
        if (watch) {
            fprintf(stderr,"M %d",gsc_frame);
            for(int b=0;b<L_FRAME;b++) fprintf(stderr," %a",(double)exc_diffQ[b]);
            fputc('\\n',stderr);
        }
''')
    anchor='    exc_dct_in[0] = 0;'
    gs=sub(gs,anchor,anchor+'''
    if(watch) {
        fprintf(stderr,"E %d",gsc_frame);
        for(int b=0;b<L_FRAME;b++) fprintf(stderr," %a",(double)exc_dct_in[b]);
        fputc('\\n',stderr); watch=0;
    }
''')
    (build/'gs_dec.c').write_text('extern int gsc_frame; int watch=0, pq_band=-1;\n'+gs)
    core=(SRC/'lib_dec/pvq_core_dec.c').read_text()
    anchor='            pvq_decode_band( st, &pulse_vector[sfm_start[is]],'
    core=sub(core,anchor,'            pq_band=is;\n'+anchor)
    (build/'pvq_core_dec.c').write_text('extern int pq_band;\n'+core)
    pvq=(SRC/'lib_dec/pvq_decode.c').read_text()
    anchor='    if( dim != 1)'
    pvq=sub(pvq,anchor,'''    int begin_offset=st->rc_offset, begin_forward=st->next_bit_pos;
    unsigned int initial_range=st->rc_range;
'''+anchor)
    anchor='    mpvq_decode_vec(&entry, h_mem, output);'
    pvq=sub(pvq,anchor,anchor+'''
    if(watch) {
        fprintf(stderr,"V %d %d %d %d %u %u %d %d %d %d %d %u",gsc_frame,pq_band,k_val,dim,
        entry.size,entry.index,entry.lead_sign_ind,begin_offset,st->rc_offset,
        begin_forward,st->next_bit_pos, initial_range);
        for(int b=0;b<dim;b++) fprintf(stderr," %d",output[b]);
        fputc('\\n',stderr);
    }
''')
    (build/'pvq_decode.c').write_text('extern int gsc_frame,watch,pq_band;\n'+pvq)
    changed={'gs_dec.c','pvq_core_dec.c','pvq_decode.c'}
    units=[build/p.name if p.name in changed else p for d in ('lib_com','lib_dec') for p in sorted((SRC/d).glob('*.c'))]
    # Build the same allocation as a standalone check, linking only reachable stock functions.
    includes=['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]
    source_units=['gs_bitallocation','pvq_com','index_pvq_opt','tools','rom_com','basop_util','basop32','basop_mpy','range_com','enh1632']
    objects=[SRC/'lib_com'/(u+'.c') for u in source_units if (SRC/'lib_com'/(u+'.c')).exists()]
    subprocess.run(['gcc','-std=gnu99','-O0','-ffunction-sections','-fdata-sections',*includes,
                    HERE/'geometry.c',*objects,'-Wl,--gc-sections','-lm','-o',build/'geometry'],check=True)
    subprocess.run([build/'geometry'],check=True)
    with (build/'compile.log').open('w') as log:
        subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',*['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')],
                        *units,HERE.parent/'gsc-excitation/frame.c','-Wl,--wrap=read_indices',
                        *([HERE/'gain.c','-Wl,--wrap=Comp_and_apply_gain'] if gain else []),'-lm','-o',build/'observe'],
                       stdout=log,stderr=subprocess.STDOUT,check=True)


if __name__=='__main__':
    import sys
    main('--gain' in sys.argv[1:])
