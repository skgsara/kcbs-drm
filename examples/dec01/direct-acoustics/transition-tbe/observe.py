"""Build an observational copy of the 3GPP floating-point decoder, leaving reference files alone."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STOCK = ROOT/'work/ref/evs/src/c-code'
WORK = ROOT/'work/dec02-spectrum/transition-tbe'
SCOPE = 'st->codec_mode == MODE1 && extl == SWB_TBE && extl_brate == SWB_TBE_1k6 && st->total_brate == ACELP_13k20 && !st->rf_flag && !st->bfi'
DECL = """void capture_transition(int);
void capture_tbe_begin(int);
void capture_tbe_end(int,int,int,const short*,int,int,const float*,const float*,float);
"""


def replace(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError('3GPP source anchor changed: '+anchor)
    return text.replace(anchor,replacement)


def build():
    build_dir = WORK/'build'
    build_dir.mkdir(parents=True, exist_ok=True)
    paths = {name: STOCK/'lib_dec'/name for name in ['acelp_core_dec.c','swb_tbe_dec.c']}
    texts = {name: path.read_text() for name,path in paths.items()}
    acelp = 'tc_subfr = tc_classif( st, st->L_frame );'
    texts['acelp_core_dec.c'] = replace(texts['acelp_core_dec.c'],acelp, acelp+'\n            capture_transition(tc_subfr);')
    begin = '''idxSubGain = (short)get_next_indice( st, NUM_BITS_SHB_SUBGAINS );
            idxFrameGain = (short)get_next_indice( st, NUM_BITS_SHB_FRAMEGAIN );'''
    text = replace(texts['swb_tbe_dec.c'],begin, 'if ('+SCOPE+') capture_tbe_begin(st->next_bit_pos);\n            '+begin)
    end = '''*Q_framegrain = (float) pow(10.0, *Q_framegrain);
    }

    return;
}'''
    text = replace(text,end, '''*Q_framegrain = (float) pow(10.0, *Q_framegrain);
        if ('''+SCOPE+''') capture_tbe_end(st->next_bit_pos,idxSubGain,idxFrameGain,lsf_idx,m_idx,grid_idx,Q_lsf,Q_subgain,*Q_framegrain);
    }

    return;
}''')
    texts['swb_tbe_dec.c'] = text
    replacements = {}
    for name,source in paths.items():
        path = build_dir/name
        path.write_text(DECL+'\n'+texts[name])
        replacements[source] = path
    units = [replacements.get(path,path) for sub in ('lib_com','lib_dec') for path in sorted((STOCK/sub).glob('*.c'))]
    executable=build_dir/'observer'
    subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing', *['-I'+str(STOCK/x) for x in ('lib_com','lib_dec','lib_enc')],
                    *units, HERE/'observe.c','-Wl,--wrap=read_indices','-lm','-o',executable],check=True)
    return executable


if __name__ == '__main__':
    print(build())
