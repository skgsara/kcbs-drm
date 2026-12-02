"""Exhaustively compare all public SHB quantizer responses to extracted TS 26.443 routines."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from measure import HERE, OUT, ROOT, digest, save


def definition(source, pattern):
    match = re.search(pattern, source)
    if not match:
        raise ValueError(f'Missing source definition {pattern}')
    start = match.start()
    first = source.index('{', match.end())
    if ';' in source[match.end():first]:
        raise ValueError('Found a declaration where a body was expected')
    level = 1
    for i in range(first+1,len(source)):
        level += (source[i]=='{')-(source[i]=='}')
        if level == 0:
            return source[start:i+1]
    raise ValueError('Unterminated function')


def run(output):
    ref=ROOT/'work/ref/evs/src/c-code'
    decoder=ref/'lib_dec/swb_tbe_dec.c'
    lsf=ref/'lib_com/lsf_tools.c'
    rom=ref/'lib_com/rom_com.c'
    limits=ref/'lib_com/cnst.h'
    src=decoder.read_text()
    tables=rom.read_text()
    constants=limits.read_text()
    names=('LPC_SHB_ORDER','NUM_Q_LSF','NUM_MAP_LSF','MAX_LSF','MIRROR_POINT_Q_CB_SIZE','SPC','SPC_plus')
    code=['#include <stdio.h>','#include <string.h>','#include "bounds.c"']
    code += [re.search(r'^#define '+name+r'\s+[^\n]+',constants,re.M)[0] for name in names]
    code.append(tables[tables.index('const float lsf_q_cb_4b['):tables.index('const float allpass_poles_3_ov_2[')])
    for func in ('Dequant_lower_LSF','Map_higher_LSF','Dequant_mirror_point'):
        code.append(definition(src,r'static void '+func+r'\(\n'))
    code.append(definition(lsf.read_text(),r'void space_lsfs \('))
    flip=src[src.index('            Dequant_mirror_point(lsf_q, m_idx, &m);'):src.index('        else\n        {\n            set_s(lsf_idx, 0, 5);')]
    # The extracted branch ends in its closing brace. Pair it with an explicit block.
    code.append('''
static void oracle(const short *indexes, int m_idx, int grid_idx, float *Q_lsf) {
    struct { int BER_detect; } state, *st=&state;
    int i;
    float m, lsf_q[10];
    Dequant_lower_LSF(indexes,lsf_q);
    {
''' + flip + '''
    space_lsfs(Q_lsf,LPC_SHB_ORDER);
}
''')
    code.append('''
int main(void) {
    const int dimensions[]={16,2,2,8,4,4};
    uint8_t key[6]; unsigned count=0, fields=0, exact[10]={0};
    float tenth_by_q0[16];
    for (int q=0;q<16;q++) {
        /* One certified fourth-octet-independent component: apply the stock
         * endpoint gap only at the upper edge, in the original float order. */
        float last=.5f-lsf_q_cb_4b[q];
        float edge=.5f-last;
        if (edge<SPC) last+=edge-SPC_plus;
        tenth_by_q0[q]=last;
    }
    for (unsigned i=0;i<8192;i++) {
        unsigned z=i;
        for (int k=5;k>=0;k--) { key[k]=z % dimensions[k]; z/=dimensions[k]; }
        float lo[10],hi[10],expected_lo[10],expected_hi[10];
        for (int j=0;j<10;j++) { expected_lo[j]=1; expected_hi[j]=0; }
        spectral_bounds(1,key,lo,hi);
        for (int branch=0;branch<256;branch++) {
            short q[5]={ key[0], (short)(8*key[1]+(branch&7)), (short)((branch>>3)&7),
                         (short)(key[2]+2*(branch>>6)), key[3] };
            float original[10],port[10];
            oracle(q,key[4],key[5],original);
            response(key,q[1],q[2],q[3],port);
            if (memcmp(original,port,sizeof(port))) return 2;
            for (int j=0;j<10;j++) {
                if (original[j]<expected_lo[j]) expected_lo[j]=original[j];
                if (original[j]>expected_hi[j]) expected_hi[j]=original[j];
            }
            count++;
        }
        if (memcmp(lo,expected_lo,sizeof(lo)) || memcmp(hi,expected_hi,sizeof(hi))) return 3;
        for (int j=0;j<10;j++) exact[j]+=lo[j]==hi[j];
        if ((lo[9]==hi[9]) != key[1] ||
            (key[1] && memcmp(&lo[9],&tenth_by_q0[key[0]],sizeof(float)))) return 4;
        fields++;
    }
    printf("%u %u",count,fields);
    for(int j=0;j<10;j++) printf(" %u",exact[j]);
    for (int j=0;j<16;j++) {
        uint32_t bits;
        memcpy(&bits,&tenth_by_q0[j],sizeof(bits));
        printf(" %u",bits);
    }
    puts("");
    return 0;
}
''')
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp);source=tmp/'audit.c'; source.write_text('\n'.join(code))
        exe=tmp/'run'
        subprocess.run(['cc','-std=c99','-Wall','-Werror','-O2','-ffp-contract=off','-I',str(HERE),
                        str(source),'-o',str(exe)],check=True)
        values=[int(x) for x in subprocess.check_output([str(exe)],text=True).split()]
        if values[:2]!=[2097152,8192] or len(values)!=28:
            raise ValueError('Incomplete codebook check')
        result=dict(acoustic_shapes=values[0],distinct_visible_controls=values[1],float32_components_per_shape=10,
                    quantized_shape_mismatches=0,component_bound_mismatches=0,
                    zero_width_per_lsf_on_all_visible_controls=values[2:12],
                    tenth_lsf_exact_iff_q1_high_bit=True, tenth_exact_f32_bits_by_q0=values[12:],
                    extracted_source_sha256=digest(source),kernel_sha256=digest(HERE/'bounds.c'),
                    independent_sources={str(p.relative_to(ref)):digest(p) for p in (decoder,lsf,rom,limits)})
    save(output,result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=OUT/'exhaustive.json')
    run(p.parse_args().output)
