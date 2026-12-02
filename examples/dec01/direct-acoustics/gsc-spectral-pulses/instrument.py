"""Build a passive stock EVS observer for the first two noisy AUDIO spectral vectors."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SRC = ROOT / "work/ref/evs/src/c-code"
WORK = ROOT / "work/dec02-spectrum/gsc-spectral-pulses"


def build():
    work = WORK / "build"
    work.mkdir(parents=True, exist_ok=True)
    src = SRC / "lib_dec/gs_dec.c"
    c = src.read_text()
    c = 'extern int gsc_frame;\nint pulse_observe=0, pulse_j=0;\n' + c
    query = '        pvq_core_dec( st, gsc_sfm_start,'
    assert c.count(query) == 1
    c = c.replace(query, '''        pulse_observe = st->GSC_noisy_speech && st->bwidth==SWB && coder_type==AUDIO &&
                         st->total_brate==13200 && st->next_bit_pos==182 && bit==51;
        pulse_j = 0;
        if (pulse_observe) {
            fprintf(stderr,"B %d %d",gsc_frame,nb_subbands);
            for(int q=0;q<nb_subbands;q++) fprintf(stderr," %d %d", max_ener_band[q],bits_per_bands[q]);
            fputc('\\n',stderr);
        }
''' + query)
    for anchor,label,variable in [('        mvr2r( exc_diffQ, st->Last_GSC_spectrum, L_FRAME );','M','exc_diffQ'),
                                  ('    exc_dct_in[0] = 0;','E','exc_dct_in')]:
        assert c.count(anchor) == 1
        c = c.replace(anchor, anchor + f'''
        if(pulse_observe) {{
            fprintf(stderr,"{label} %d",gsc_frame);
            for(int q=0;q<32;q++) fprintf(stderr," %a",(double){variable}[q]);
            fputc('\\n',stderr);
        }}
'''+('        pulse_observe=0;\n' if label=='E' else ''))
    (work / 'gs_dec.c').write_text(c)
    src = SRC / "lib_dec/pvq_decode.c"
    c = 'extern int gsc_frame, pulse_observe, pulse_j;\n' + src.read_text()
    anchor='    mpvq_decode_vec(&entry, h_mem, output);'
    assert c.count(anchor)==1
    c=c.replace(anchor,anchor+'''
    if (pulse_observe) {
        fprintf(stderr,"V %d %d %d %d %u %d",gsc_frame,pulse_j++,k_val,dim,entry.index,entry.lead_sign_ind);
        for(int q=0;q<dim;q++) fprintf(stderr," %d",output[q]);
        fputc('\\n',stderr);
    }''')
    (work/'pvq_decode.c').write_text(c)
    patched={'gs_dec.c','pvq_decode.c'}
    units = [(work/p.name if p.name in patched else p) for folder in ['lib_com','lib_dec'] for p in sorted((SRC/folder).glob('*.c'))]
    binary=work/'observe'
    with (work/'compilation.log').open('w') as log:
        subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',*['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')],
                        *units,HERE.parent/'gsc-excitation/frame.c','-Wl,--wrap=read_indices','-lm','-o',binary],
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    return binary


def build_reference_tables():
    includes = ['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]
    for main, units, output in [
            ('codebook', ['index_pvq_opt', 'rom_com'], 'both.i8'),
            ('basis', ['edct', 'fft', 'rom_com'], 'basis.f32')]:
        executable = WORK / 'build' / main
        subprocess.run(['gcc','-std=gnu99','-O0','-ffunction-sections','-fdata-sections',
                        *includes,HERE/(main+'.c'),*[SRC/'lib_com'/(u+'.c') for u in units],
                        '-Wl,--gc-sections','-lm','-o',executable],check=True)
        with (WORK/output).open('wb') as out:
            subprocess.run([executable],stdout=out,check=True)


if __name__=='__main__':
    build()
    build_reference_tables()
