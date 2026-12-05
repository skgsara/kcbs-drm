#!/usr/bin/env python3
"""Build a field-trace EVS decoder (TS 26.443 floating point) for the HQ low-rate field map.

    python3 examples/dec03/hq-stage0/build_trace.py [--out work/hq-stage0/trace]

Copies work/ref/evs/src/c-code/{lib_com,lib_dec,lib_enc} to OUT/src (the reference tree is never
touched), inserts fprintf(stderr, ...) lines into four decoder files, and builds OUT/EVS_dec_hqtrace with
gcc exactly as scripts/build_evs_gcc_independent.py builds the stock decoder (-O0 -std=gnu99
-fno-strict-aliasing, lib_com + lib_dec). The prints only read decoder state, so the PCM output must be
byte-identical to the stock decoder's (checked by fieldmap.py --check).

Trace lines (stderr, one per event; F = 0-based frame counter = G.192 frame index):
  HQF,F,bfi_in,bfi,core,codec_mode,last_core_in,total_brate,BER_detect     every frame (decoder.c)
  HQC,F,entry,bfi,hq_core_type,core_switching_flag,next_bit_pos,last_core,prev_bfi,prev_hqswb_clas
  HQC,F,nbits,num_bits,next_bit_pos       num_bits after core-switch preparation and signalling
  HQC,F,ecu,last_fec,ph_ecu_active,time_offs                              bad HQ frames (hq_ecu)
  HQC,F,lrdone,next_bit_pos,is_transient,BER_detect                       after hq_lr_dec()
  HQT,F,entry,next_bit_pos,num_bits,prev_hqswb_clas,pk0,pk1,pk2,pk3        hq_lr_dec() entry
  HQT,F,envstart,next_bit_pos,hqswb_clas,is_transient,num_bits,bands,pk0..pk3 (peaks after the reset)
  HQT,F,cmode,next_bit_pos,deng_cmode                                     pointer after the cmode bit
  HQT,F,lsbstart,next_bit_pos,bands                                       deng_cmode=1, non-transient
  HQT,F,envend,next_bit_pos,ebits
  HQT,F,berange,min_band_energy,max_band_energy,fail
  HQT,F,p2aend,next_bit_pos,n_flags,mask(bit k = flag of band bands-n+k)
  HQT,F,spt,next_bit_pos,n_read,n_set,mask_set
  HQT,F,flagsend,next_bit_pos,bit_budget
  HQT,F,bbfail,next_bit_pos,bit_budget                                    bit_budget < 2 exit
  HQT,F,bafail,next_bit_pos,bit_budget                                    bit_budget < 0 after allocation
  HQT,F,tcqstart,next_bit_pos,bit_budget
  HQT,F,tcqend,next_bit_pos
  HQT,F,fgend,next_bit_pos
  HQT,F,bweend,next_bit_pos
The insertion anchors for envstart/envend/flagsend/tcqstart/tcqend/fgend/bweend/cmode/lsbstart are the
ones of docs/consult/hq-music-trace/patch_trace.py (commit ee6495f); the rest are additions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT/'work/ref/evs/src/c-code'


class Patcher:
    def __init__(self, path):
        self.path = path
        self.t = path.read_text(errors='replace')

    def rep(self, a, b, n=1):
        assert self.t.count(a) == n, (self.path.name, a, self.t.count(a))
        self.t = self.t.replace(a, b)

    def save(self):
        self.path.write_text(self.t)


def P(key, fmt, args):
    """fprintf line for HQT/HQC records; F is the global frame counter of decoder.c."""
    return f'fprintf(stderr,"{key},%ld,{fmt}\\n",frame,{args});'


def patch(src):
    # ---- decoder.c: per-frame record
    p = Patcher(src/'lib_dec/decoder.c')
    p.rep('long frame = 0;                 /* Counter of frames */\n',
          'long frame = 0;                 /* Counter of frames */\n'
          'static int hqt_bfi_in, hqt_last_core_in;\n')
    p.rep('            /* run the main decoding routine */\n',
          '            hqt_bfi_in = st->bfi; hqt_last_core_in = st->last_core;\n'
          '            /* run the main decoding routine */\n')
    p.rep("            /* convert 'float' output data to 'short' */\n",
          '            fprintf(stderr,"HQF,%ld,%d,%d,%d,%d,%d,%ld,%d\\n",frame,hqt_bfi_in,(int)st->bfi,(int)st->core,'
          '(int)st->codec_mode,hqt_last_core_in,(long)st->total_brate,(int)st->BER_detect);\n'
          "            /* convert 'float' output data to 'short' */\n")
    p.save()

    # ---- hq_core_dec.c
    p = Patcher(src/'lib_dec/hq_core_dec.c')
    p.rep('#include "rom_com.h"\n', '#include "rom_com.h"\n#include <stdio.h>\nextern long frame;\n')
    p.rep('    num_bits = (short)(st->total_brate / 50);\n',
          '    num_bits = (short)(st->total_brate / 50);\n    '
          + P('HQC', 'entry,%d,%d,%d,%d,%d,%d,%d',
              '(int)st->bfi,(int)hq_core_type,(int)core_switching_flag,(int)st->next_bit_pos,(int)st->last_core,'
              '(int)st->prev_bfi,(int)st->prev_hqswb_clas') + '\n')
    p.rep('        /* subtract signalling bits */\n        num_bits -= st->next_bit_pos;\n',
          '        /* subtract signalling bits */\n        num_bits -= st->next_bit_pos;\n        '
          + P('HQC', 'nbits,%d,%d', '(int)num_bits,(int)st->next_bit_pos') + '\n')
    p.rep('                    st->mag_chg_1st, st->Xavg, &st->beta_mute, output_frame, st );\n',
          '                    st->mag_chg_1st, st->Xavg, &st->beta_mute, output_frame, st );\n            '
          + P('HQC', 'ecu,%d,%d,%d', '(int)st->last_fec,(int)st->ph_ecu_active,(int)st->time_offs') + '\n')
    p.rep('            hq_lr_dec( st, t_audio_q, inner_frame, num_bits, &is_transient );\n',
          '            hq_lr_dec( st, t_audio_q, inner_frame, num_bits, &is_transient );\n            '
          + P('HQC', 'lrdone,%d,%d,%d', '(int)st->next_bit_pos,(int)is_transient,(int)st->BER_detect') + '\n')
    p.save()

    # ---- hq_lr_dec.c
    p = Patcher(src/'lib_dec/hq_lr_dec.c')
    p.rep('#include "basop_util.h"\n', '#include "basop_util.h"\n#include <stdio.h>\nextern long frame;\n')
    pk = '(int)st->prev_SWB_peak_pos[0],(int)st->prev_SWB_peak_pos[1],(int)st->prev_SWB_peak_pos[2],(int)st->prev_SWB_peak_pos[3]'
    p.rep('    bwe_br = st->core_brate;\n',
          '    bwe_br = st->core_brate;\n    '
          + P('HQT', 'entry,%d,%d,%d,%d,%d,%d,%d', '(int)st->next_bit_pos,(int)num_bits,(int)st->prev_hqswb_clas,' + pk) + '\n')
    p.rep('    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n',
          '    ' + P('HQT', 'envstart,%d,%d,%d,%d,%d,%d,%d,%d,%d',
                     '(int)st->next_bit_pos,(int)hqswb_clas,(int)*is_transient,(int)num_bits,(int)bands,' + pk) + '\n'
          '    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n'
          '    ' + P('HQT', 'envend,%d,%d', '(int)st->next_bit_pos,(int)ebits') + '\n'
          '    { float hqt_mn = 1e9f, hqt_mx = -1e9f; int hqt_k;\n'
          '      for( hqt_k = 0; hqt_k < bands; hqt_k++ ) { if( band_energy[hqt_k] < hqt_mn ) hqt_mn = band_energy[hqt_k];'
          ' if( band_energy[hqt_k] > hqt_mx ) hqt_mx = band_energy[hqt_k]; }\n'
          '      ' + P('HQT', 'berange,%.5f,%.5f,%d', 'hqt_mn,hqt_mx,(int)(hqt_mx > 45.0f || hqt_mn < -6.7f)') + ' }\n')
    p.rep('    /* safety check in case of bit errors */\n    if( bit_budget < 2 )\n    {\n',
          '    ' + P('HQT', 'flagsend,%d,%d', '(int)st->next_bit_pos,(int)bit_budget') + '\n'
          '    /* safety check in case of bit errors */\n    if( bit_budget < 2 )\n    {\n'
          '        ' + P('HQT', 'bbfail,%d,%d', '(int)st->next_bit_pos,(int)bit_budget') + '\n')
    p.rep('    if( bit_budget < 0 )\n    {\n        st->BER_detect = 1;\n        bit_budget     = 0;\n',
          '    if( bit_budget < 0 )\n    {\n        ' + P('HQT', 'bafail,%d,%d', '(int)st->next_bit_pos,(int)bit_budget') + '\n'
          '        st->BER_detect = 1;\n        bit_budget     = 0;\n')
    p.rep('    tcq_core_LR_dec( st, inp_vector,',
          '    ' + P('HQT', 'tcqstart,%d,%d', '(int)st->next_bit_pos,(int)bit_budget') + '\n    tcq_core_LR_dec( st, inp_vector,')
    p.rep('    /* Prepare floating Rk for next modules */',
          '    ' + P('HQT', 'tcqend,%d', '(int)st->next_bit_pos') + '\n    /* Prepare floating Rk for next modules */')
    p.rep('    /*restore the band information */',
          '    ' + P('HQT', 'fgend,%d', '(int)st->next_bit_pos') + '\n    /*restore the band information */')
    p.rep('    /* bandwidth switching */',
          '    ' + P('HQT', 'bweend,%d', '(int)st->next_bit_pos') + '\n    /* bandwidth switching */')
    p.rep('    deng_cmode = (short) get_next_indice( st, BITS_DE_CMODE );\n',
          '    deng_cmode = (short) get_next_indice( st, BITS_DE_CMODE );\n    '
          + P('HQT', 'cmode,%d,%d', '(int)st->next_bit_pos,(int)deng_cmode') + '\n')
    p.rep('    /* Decoding LSB bit packing */\n',
          '    ' + P('HQT', 'lsbstart,%d,%d', '(int)st->next_bit_pos,(int)bands') + '\n    /* Decoding LSB bit packing */\n')
    # pointer and values after the p2a (tonality) flags
    p.rep('        p2a_flags[k] = (short) get_next_indice( st, 1 );\n        j++;\n    }\n\n    return( j );\n',
          '        p2a_flags[k] = (short) get_next_indice( st, 1 );\n        j++;\n    }\n'
          '    { int hqt_m = 0, hqt_k; for( hqt_k = bands - p2a_bands; hqt_k < bands; hqt_k++ ) '
          'hqt_m |= (p2a_flags[hqt_k] ? 1 : 0) << (hqt_k - (bands - p2a_bands));\n'
          '      ' + P('HQT', 'p2aend,%d,%d,%d', '(int)st->next_bit_pos,(int)j,hqt_m') + ' }\n\n    return( j );\n')
    # band-shortening flags: how many read, how many set
    p.rep('        kpos++;\n        j++;\n    }\n\n    return;\n}\n',
          '        kpos++;\n        j++;\n    }\n'
          '    { int hqt_r = 0, hqt_s = 0, hqt_m = 0, hqt_j;\n'
          '      for( hqt_j = 0; hqt_j < SPT_SHORTEN_SBNUM; hqt_j++ ) { if( p2a_flags[bands - SPT_SHORTEN_SBNUM + hqt_j] == 1 ) hqt_r++;'
          ' if( spt_shorten_flag[hqt_j] ) { hqt_s++; hqt_m |= 1 << hqt_j; } }\n'
          '      ' + P('HQT', 'spt,%d,%d,%d,%d', '(int)st->next_bit_pos,hqt_r,hqt_s,hqt_m') + ' }\n\n    return;\n}\n')
    p.save()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=str(ROOT/'work/hq-stage0/trace'))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    src = out/'src'
    if src.exists():
        shutil.rmtree(src)
    for sub in ('lib_com', 'lib_dec', 'lib_enc'):
        shutil.copytree(SRC/sub, src/sub)
    patch(src)
    files = sorted((src/'lib_com').glob('*.c')) + sorted((src/'lib_dec').glob('*.c'))
    binary = out/'EVS_dec_hqtrace'
    args = ['-O0', '-std=gnu99', '-fno-strict-aliasing']
    args += ['-I' + str(src/sub) for sub in ('lib_com', 'lib_dec', 'lib_enc')]
    args += [str(f) for f in files] + ['-lm', '-o', str(binary)]
    rsp = out/'dec.rsp'
    rsp.write_text('\n'.join('"' + s.replace('"', '\\"') + '"' for s in args), encoding='utf-8')
    r = subprocess.run(['gcc', '@' + str(rsp)], capture_output=True, timeout=1200)
    (out/'dec.log').write_bytes(r.stdout + b'\n' + r.stderr)
    if r.returncode:
        print(r.stderr.decode(errors='replace')[-4000:])
        raise SystemExit(r.returncode)
    patched = ['lib_dec/decoder.c', 'lib_dec/hq_core_dec.c', 'lib_dec/hq_lr_dec.c']
    info = dict(binary=str(binary.relative_to(ROOT)), source=str(SRC.relative_to(ROOT)), source_files=len(files),
                cflags=args[:3], patched_files=patched,
                patched_sha256={f: hashlib.sha256((src/f).read_bytes()).hexdigest() for f in patched},
                reference_sha256={f: hashlib.sha256((SRC/f).read_bytes()).hexdigest() for f in patched},
                binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                gcc=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0])
    (out/'build.json').write_text(json.dumps(info, indent=1) + '\n')
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
