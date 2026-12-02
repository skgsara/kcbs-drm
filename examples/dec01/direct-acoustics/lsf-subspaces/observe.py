"""Build stock EVS with passive residual and pre/post stabilization readouts."""
from pathlib import Path
import subprocess
import geometry as g

def main():
    stock=g.ROOT/'work/ref/evs/src/c-code'
    source=stock/'lib_dec/lsf_dec.c'
    body='extern long frame;\n'+source.read_text()
    marker='    /* Sort the quantized vector */'
    if body.count(marker)!=1:
        raise ValueError('Unrecognized public LSF decoder')
    active='(mode_lvq==6 || mode_lvq==11) && nBits==31'
    begin='''    if (COND) {
        fprintf(stderr,"ENDLSF %ld %d %d",frame,mode_lvq,predmode);
        for (int j=0;j<16;j++) fprintf(stderr," %.9g",mem_AR[j]);
        for (int j=0;j<16;j++) fprintf(stderr," %.9g",qlsf[j]);
    }
'''.replace('COND',active)
    after='''    if (COND) {
        for (int j=0;j<16;j++) fprintf(stderr," %.9g",qlsf[j]);
        fputc('\\n',stderr);
    }
'''.replace('COND',active)
    marker2='    reorder_lsf( qlsf, MODE1_LSF_GAP, M, int_fs );'
    position=body.index(marker)
    body=body[:position]+begin+body[position:].replace(marker2,marker2+'\n'+after,1)
    patched=g.WORK/'lsf_dec.c'
    patched.write_text(body)
    codes=[p for d in ('lib_com','lib_dec') for p in sorted((stock/d).glob('*.c')) if p!=source]
    exe=g.WORK/'observer'
    subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',
                    *['-I'+str(stock/d) for d in ('lib_com','lib_dec','lib_enc')],*codes,patched,
                    g.HERE/'observer.c','-Wl,--wrap=vq_dec_lvq','-lm','-o',exe],check=True)
    names={'hyun':g.ROOT/'work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01/speech.192'}
    for name in ('address','snow','weather','flats'):
        names[name]=g.ROOT/'work/dec02-spectrum/north-korean-narration/prepared'/name/'speech.192'
    for name,stream in names.items():
        print(name,flush=True)
        with (g.WORK/(name+'.trace')).open('wb') as fd:
            subprocess.run([exe,'-q','32',stream,g.WORK/(name+'.pcm')],check=True,stderr=fd,stdout=subprocess.DEVNULL)

if __name__=='__main__':
    main()
