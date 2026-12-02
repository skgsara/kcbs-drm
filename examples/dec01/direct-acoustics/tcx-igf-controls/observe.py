"""Instrument three stock decoder read positions without changing the received bitstream."""
from hashlib import file_digest
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STOCK = ROOT / 'work/ref/evs/src/c-code'
WORK = ROOT / 'work/dec02-spectrum/tcx-igf-controls'
PRM = '3639e20bbd5bbcd56431364a56535c2a170871d713ab1b7553381e30f164ab88'


def digest(p):
    with p.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def edit(text, anchor, changed):
    if text.count(anchor) != 1:
        raise ValueError(f'Stock anchor changed: {anchor}')
    return text.replace(anchor, changed)


def build():
    src = STOCK / 'lib_dec/dec_prm.c'
    if digest(src) != PRM:
        raise ValueError('Unexpected public stock release')
    code = src.read_text()
    begin = '        /* TCX Gain = 7 bits */\n        prm[j++] = get_next_indice(st, 7);'
    code = edit(code,begin, '        int observation_gain = st->next_bit_pos;\n' + begin)
    ltp = '        j += 3;\n\n        /* TCX spectral data */'
    code = edit(code,ltp, '        int observation_ltp = prm[j];\n' + ltp)
    ctx = '        /*Context HM flag*/\n        if ( st->tcx_cfg.ctx_hm && (st->last_core_bs != ACELP_CORE) )'
    code = edit(code,ctx, '        int observation_context = st->next_bit_pos;\n' + ctx)
    igf = '            IGFDecReadLevel( &st->hIGFDec, st, (st->last_core_bs == ACELP_CORE)?IGF_GRID_LB_TRAN:IGF_GRID_LB_NORM, 1 );'
    code = edit(code,igf, '            int observation_zero = ' + igf.strip() + '''
            if (st->mdct_sw == MODE1 && st->bwidth == SWB && st->total_brate == 13200) {
                extern long frame;
                fprintf(stderr, "GAPCTRL %ld %d %d %d %d %d %d %d %d %d %d\\n",
                        frame, observation_gain, observation_ltp, observation_context,
                        st->last_core_bs, flag_ctx_hm, n, observation_zero, st->tcx_cfg.ctx_hm,
                        st->tcx_cfg.fIsTNSAllowed, st->tcx_lpc_shaped_ari);
            }
''')
    b = WORK / 'build'
    b.mkdir(parents=True, exist_ok=True)
    changed = b / src.name
    changed.write_text('#include <stdio.h>\n' + code)
    units = [changed if p == src else p for folder in ('lib_com','lib_dec') for p in sorted((STOCK/folder).glob('*.c'))]
    with (b/'build.log').open('wb') as log:
        subprocess.run(['gcc','-O0','-std=gnu99','-fno-strict-aliasing',*['-I'+str(STOCK/x) for x in ('lib_dec','lib_com','lib_enc')],
                        *units,'-lm','-o',b/'EVS_dec_trace'], stdout=log,stderr=log,check=True)
    return b/'EVS_dec_trace'


if __name__ == '__main__':
    print(build())
