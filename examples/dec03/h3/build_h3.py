#!/usr/bin/env python3
"""Build the H3 development decoder: EVS reference decoder (TS 26.443 16.3.0, floating point) with the
H3 decoder hook of the HQ music consult memo (commit a7dbee1, "H3 decoder-hook specification").

    python3 examples/dec03/h3/build_h3.py [--out work/h3] [--jobs 2]

Copies work/ref/evs/src/c-code/{lib_com,lib_dec,lib_enc} to OUT/src (the reference tree is never
touched), adds lib_dec/h3_hook.{c,h} from this directory, patches lib_dec/hq_lr_dec.c and
lib_dec/hq_core_dec.c by asserted string replacements, and builds OUT/EVS_dec_h3 with gcc -O0 -std=gnu99
-fno-strict-aliasing from lib_com + lib_dec (as scripts/build_evs_gcc_independent.py builds the stock
decoder), every compiler process under nice -n 15, at most --jobs at once. Objects are cached in
OUT/obj by a hash of source, headers and flags. Writes OUT/build.json and examples/dec03/h3/build.json
(binary sha256, file hashes, the unified diff against the reference) and examples/dec03/h3/h3.patch.

What the patch does (see h3_hook.c for the side-channel interface):
  hq_lr_dec.c   the body of hq_lr_dec() becomes static hq_lr_dec_body(..., H3Ctx *h3c); hq_lr_dec() calls
                it with NULL (stock) and the new entry hq_lr_dec_h3() with a context. With a context the
                body records the class, pointers, budgets and E[k] = Ep[k], returns early for ineligible
                frames (modes 1-3), and one `if` replaces fields 7 and 8 (TCQ, fine gains, noise filling)
                by a pointer advance of the post-allocation bit_budget + Ngq*gqbits and the rescale; the
                extension then runs stock; prev_ener_shb and updat_prev_frm() are skipped (modes 1-3).
                Mode 4 (oracle) runs the stock body unchanged and can keep the core spectra for test T4.
  hq_core_dec.c lost-frame branch: h3_apply() directly after hq_ecu(). Test-only probes (no-ops unless
                their environment variables are set): h3_good_pre()/h3_good_post() around the stock
                hq_lr_dec() call (T2, T4 on good frames) and h3_t1_good() after the inverse transform (T1).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SRC = ROOT/'work/ref/evs/src/c-code'
CFLAGS = ['-O0', '-std=gnu99', '-fno-strict-aliasing']
PATCHED = ['lib_dec/hq_lr_dec.c', 'lib_dec/hq_core_dec.c']
ADDED = ['lib_dec/h3_hook.c', 'lib_dec/h3_hook.h']


class Patcher:
    def __init__(self, path):
        self.path = path
        self.t = path.read_text(errors='replace')

    def rep(self, a, b, n=1):
        assert self.t.count(a) == n, (self.path.name, a[:80], self.t.count(a))
        self.t = self.t.replace(a, b)

    def save(self):
        self.path.write_text(self.t)


def patch_hq_lr_dec(src):
    p = Patcher(src/'lib_dec/hq_lr_dec.c')
    p.rep('#include "basop_util.h"\n', '#include "basop_util.h"\n#include "h3_hook.h"\n')

    # the body becomes static with an H3 context argument
    p.rep('void hq_lr_dec(\n'
          '    Decoder_State *st,            /* i/o: decoder state structure         */\n'
          '    float yout[],         /* o  : transform-domain output coefs.  */\n'
          '    const short inner_frame,    /* i  : inner frame length              */\n'
          '    short num_bits,       /* i  : number of available bits        */\n'
          '    short *is_transient   /* o  : transient flag                  */\n'
          ')\n{\n',
          'static void hq_lr_dec_body(\n'
          '    Decoder_State *st,            /* i/o: decoder state structure         */\n'
          '    float yout[],         /* o  : transform-domain output coefs.  */\n'
          '    const short inner_frame,    /* i  : inner frame length              */\n'
          '    short num_bits,       /* i  : number of available bits        */\n'
          '    short *is_transient,  /* o  : transient flag                  */\n'
          '    H3Ctx *h3c            /* i/o: H3 context, NULL in the stock decoder */\n'
          ')\n{\n')

    # class (eligibility 3)
    p.rep('        /* decode transient flag */\n        *is_transient = (short)get_next_indice( st, 1 );\n        num_bits--;\n    }\n\n',
          '        /* decode transient flag */\n        *is_transient = (short)get_next_indice( st, 1 );\n        num_bits--;\n    }\n\n'
          '    if( h3c != NULL )\n'
          '    {\n'
          '        h3c->clas = ( st->bwidth == SWB && ( bwe_br == HQ_16k40 || bwe_br == HQ_13k20 ) ) ? hqswb_clas : *is_transient;\n'
          '        if( h3c->mode != 4 && h3c->clas != HQ_NORMAL && h3c->clas != HQ_HARMONIC )\n'
          '        {\n'
          '            h3c->reason = ( h3c->clas == HQ_TRANSIENT ) ? H3R_TRANSIENT : H3R_HVQ;\n'
          '            set_f( yout, 0, inner_frame );\n'
          '            return;\n'
          '        }\n'
          '    }\n\n')

    p.rep('    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n',
          '    ebits = band_energy_dequant( st, band_energy, bands, L_qint, eref_fx, *is_transient );\n'
          '    if( h3c != NULL )\n'
          '    {\n'
          '        h3c->ptr_after_env = st->next_bit_pos;\n'
          '    }\n')

    # range failure (eligibility 4)
    p.rep('        if( band_energy[k] > 45.0f || band_energy[k] < -6.7f )\n        {\n            st->BER_detect = 1;\n',
          '        if( band_energy[k] > 45.0f || band_energy[k] < -6.7f )\n        {\n'
          '            if( h3c != NULL )\n'
          '            {\n'
          '                h3c->reason = H3R_RANGE;\n'
          '            }\n'
          '            st->BER_detect = 1;\n')

    # pointer after the p2a and band-shortening flags; bit_budget >= 2 before the allocation
    p.rep('    /* safety check in case of bit errors */\n    if( bit_budget < 2 )\n',
          '    if( h3c != NULL )\n'
          '    {\n'
          '        h3c->ptr_after_flags = st->next_bit_pos;\n'
          '        h3c->bit_budget_pre = bit_budget;\n'
          '        if( bit_budget < 2 && h3c->reason == H3R_OK )\n'
          '        {\n'
          '            h3c->reason = H3R_BUDGET_PRE;\n'
          '        }\n'
          '    }\n\n'
          '    /* safety check in case of bit errors */\n    if( bit_budget < 2 )\n')

    # after the allocation: keep E, decide eligibility, then one `if` separates the two paths (step 4)
    p.rep('    if( bit_budget < 0 )\n    {\n        st->BER_detect = 1;\n        bit_budget     = 0;\n    }\n\n'
          '    tcq_core_LR_dec( st, inp_vector,',
          '    if( h3c != NULL )\n'
          '    {\n'
          '        h3c->bit_budget_after_alloc = bit_budget;\n'
          '        h3c->ngq_bits = Ngq * gqbits;\n'
          '        h3c->bands = bands;\n'
          '        h3c->length = length;\n'
          '        for( k = 0; k < bands; k++ )\n'
          '        {\n'
          '            /* H3 step 3: copy now, hq2_noise_inject() overwrites Ep[]. Ep[] is fixed point with a resolution\n'
          '               of 64 (zero below band_energy 6), so E[k] is 2^band_energy[k], the target energy\n'
          '               mdct_spectrum_denorm() uses, unless use_ep */\n'
          '            h3c->Ep[k] = Ep[k];\n'
          '            h3c->E[k] = h3c->use_ep ? Ep[k] : (float) pow( 2.0f, band_energy[k] );\n'
          '            h3c->band_energy[k] = band_energy[k];\n'
          '        }\n'
          '        if( h3c->reason == H3R_OK )\n'
          '        {\n'
          '            if( bit_budget < 0 )\n'
          '            {\n'
          '                h3c->reason = H3R_BUDGET_POST;\n'
          '            }\n'
          '            else if( st->BER_detect )\n'
          '            {\n'
          '                h3c->reason = H3R_BER;\n'
          '            }\n'
          '            else if( h3c->ptr_limit > 0 && h3c->ptr_after_flags > h3c->ptr_limit )\n'
          '            {\n'
          '                h3c->reason = H3R_PTR;\n'
          '            }\n'
          '        }\n'
          '        if( h3c->mode != 4 && h3c->reason != H3R_OK )\n'
          '        {\n'
          '            set_f( yout, 0, inner_frame );\n'
          '            return;\n'
          '        }\n'
          '    }\n\n'
          '    if( bit_budget < 0 )\n    {\n        st->BER_detect = 1;\n        bit_budget     = 0;\n    }\n\n'
          '    if( h3c != NULL && h3c->mode != 4 )\n'
          '    {\n'
          '        /* H3 step 4: skip fields 7 and 8 by the post-allocation bit_budget plus the fine-gain bits */\n'
          '        st->next_bit_pos += bit_budget + Ngq * gqbits;\n'
          '        for( k = 0; k < BANDS_MAX; k++ )\n'
          '        {\n'
          '            npulses[k] = 0;\n'
          '        }\n'
          '        ni_seed = 0;\n'
          '        if( flag_spt == 1 )\n'
          '        {\n'
          '            spt_shorten_domain_band_restore( bands, band_start, band_end, band_width, org_band_start, org_band_end, org_band_width );\n'
          '        }\n'
          '        /* H3 step 5: rescale the concealment coefficients to the decoded band energies */\n'
          '        h3_rescale( h3c, y2, band_start, band_end, bands );\n'
          '        for( i = 0; i < band_end[bands-1]+1; i++ )\n'
          '        {\n'
          '            y2_ni[i] = y2[i];\n'
          '        }\n'
          '    }\n'
          '    else\n'
          '    {\n'
          '    tcq_core_LR_dec( st, inp_vector,')

    # mode-4 capture points (test T4)
    p.rep('    mdct_spectrum_denorm( inp_vector, y2, band_start, band_end, band_width, band_energy, npulses, bands, ld_slope, pd_thresh );\n',
          '    mdct_spectrum_denorm( inp_vector, y2, band_start, band_end, band_width, band_energy, npulses, bands, ld_slope, pd_thresh );\n'
          '    if( h3c != NULL && h3c->capture )\n'
          '    {\n'
          '        mvr2r( y2, h3c->core_pre, L_FRAME32k );\n'
          '    }\n')
    p.rep('    mvr2r( y2, y2_org, L_FRAME32k );\n',
          '    mvr2r( y2, y2_org, L_FRAME32k );\n'
          '    if( h3c != NULL && h3c->capture )\n'
          '    {\n'
          '        mvr2r( y2, h3c->core_org, L_FRAME32k );\n'
          '    }\n')
    p.rep('                      st->last_ni_gain, st->last_env, &st->last_max_pos_pulse, p2a_flags, p2a_bands, hqswb_clas, st->bwidth, bwe_br );\n',
          '                      st->last_ni_gain, st->last_env, &st->last_max_pos_pulse, p2a_flags, p2a_bands, hqswb_clas, st->bwidth, bwe_br );\n'
          '    if( h3c != NULL && h3c->capture )\n'
          '    {\n'
          '        set_f( h3c->core_ni, 0.0f, L_FRAME48k );\n'
          '        mvr2r( y2_ni, h3c->core_ni, band_end[bands-1]+1 );\n'
          '        for( k = 0; k < bands; k++ )\n'
          '        {\n'
          '            h3c->npulses[k] = npulses[k];\n'
          '            h3c->band_start[k] = band_start[k];\n'
          '            h3c->band_end[k] = band_end[k];\n'
          '        }\n'
          '    }\n'
          '    }\n')

    # modes 1-3: step 7, no state updates; hand y2 (after the stock extension and final copy) to h3_apply()
    p.rep('    /* bandwidth switching */\n',
          '    if( h3c != NULL && h3c->mode != 4 )\n'
          '    {\n'
          '        /* H3 step 7: no prev_ener_shb update, no updat_prev_frm() */\n'
          '        set_f( h3c->y2, 0.0f, L_FRAME48k );\n'
          '        mvr2r( y2, h3c->y2, length );\n'
          '        h3c->ptr_end = st->next_bit_pos;\n'
          '        return;\n'
          '    }\n\n'
          '    /* bandwidth switching */\n')

    # end of the body (mode 4 records the pointer), then the two entries
    p.rep('                    st->prev_SWB_peak_pos, prev_SWB_peak_pos_tmp, &st->prev_frm_hfe2, &st->prev_stab_hfe2, st->bws_cnt );\n\n'
          '    return;\n}\n',
          '                    st->prev_SWB_peak_pos, prev_SWB_peak_pos_tmp, &st->prev_frm_hfe2, &st->prev_stab_hfe2, st->bws_cnt );\n\n'
          '    if( h3c != NULL )\n'
          '    {\n'
          '        h3c->ptr_end = st->next_bit_pos;\n'
          '    }\n\n'
          '    return;\n}\n\n'
          '/*-------------------------------------------------------------------*\n'
          ' * hq_lr_dec()\n'
          ' *\n'
          ' * HQ low rate decoding routine (stock entry)\n'
          ' *-------------------------------------------------------------------*/\n\n'
          'void hq_lr_dec(\n'
          '    Decoder_State *st,            /* i/o: decoder state structure         */\n'
          '    float yout[],         /* o  : transform-domain output coefs.  */\n'
          '    const short inner_frame,    /* i  : inner frame length              */\n'
          '    short num_bits,       /* i  : number of available bits        */\n'
          '    short *is_transient   /* o  : transient flag                  */\n'
          ')\n{\n'
          '    hq_lr_dec_body( st, yout, inner_frame, num_bits, is_transient, NULL );\n\n'
          '    return;\n}\n\n'
          '/*-------------------------------------------------------------------*\n'
          ' * hq_lr_dec_h3()\n'
          ' *\n'
          ' * H3 entry: same body, with an H3 context (h3_hook.c)\n'
          ' *-------------------------------------------------------------------*/\n\n'
          'void hq_lr_dec_h3(\n'
          '    Decoder_State *st,            /* i/o: decoder state structure (a snapshot is restored by the caller) */\n'
          '    H3Ctx *h,             /* i/o: H3 context                      */\n'
          '    float yout[],         /* o  : scratch output (mode 4: the stock yout) */\n'
          '    const short inner_frame,    /* i  : inner frame length              */\n'
          '    short num_bits,       /* i  : number of available bits        */\n'
          '    short *is_transient   /* o  : transient flag                  */\n'
          ')\n{\n'
          '    hq_lr_dec_body( st, yout, inner_frame, num_bits, is_transient, h );\n\n'
          '    return;\n}\n')
    p.save()


def patch_hq_core_dec(src):
    p = Patcher(src/'lib_dec/hq_core_dec.c')
    p.rep('#include "rom_com.h"\n', '#include "rom_com.h"\n#include "h3_hook.h"\n')
    # insertion point: lost-frame branch, directly after hq_ecu() and before the old_is_transient shift
    p.rep('                    st->mag_chg_1st, st->Xavg, &st->beta_mute, output_frame, st );\n',
          '                    st->mag_chg_1st, st->Xavg, &st->beta_mute, output_frame, st );\n'
          '            h3_apply( st, t_audio_q, output_frame, inner_frame );\n')
    # test-only probes around the stock low-rate call (T2, T4 on good frames)
    p.rep('            hq_lr_dec( st, t_audio_q, inner_frame, num_bits, &is_transient );\n',
          '            h3_good_pre( st, inner_frame, num_bits, core_switching_flag );\n'
          '            hq_lr_dec( st, t_audio_q, inner_frame, num_bits, &is_transient );\n'
          '            h3_good_post( t_audio_q, inner_frame );\n')
    # test-only probe after the inverse transform (T1 on good frames)
    p.rep('            inverse_transform( t_audio_q, wtda_audio, is_transient, output_frame, inner_frame );\n        }\n    }\n',
          '            inverse_transform( t_audio_q, wtda_audio, is_transient, output_frame, inner_frame );\n        }\n    }\n'
          '    h3_t1_good( t_audio_q, wtda_audio, st->bfi, is_transient, output_frame, inner_frame );\n')
    p.save()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compile_all(src, obj, files, jobs):
    incs = ['-I' + str(src/sub) for sub in ('lib_com', 'lib_dec', 'lib_enc')]
    hdr = hashlib.sha256()
    for h in sorted(src.glob('lib_*/*.h')):
        hdr.update(h.relative_to(src).as_posix().encode() + b'\0' + h.read_bytes())
    hdr = hdr.hexdigest()

    def one(f):
        rel = f.relative_to(src)
        o = obj/rel.with_suffix('.o')
        k = o.with_suffix('.key')
        key = hashlib.sha256(json.dumps([hdr, CFLAGS, sha(f)]).encode()).hexdigest()
        if o.exists() and k.exists() and k.read_text() == key:
            return o, False, b''
        o.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(['nice', '-n', '15', 'gcc', *CFLAGS, *incs, '-c', str(f), '-o', str(o)],
                           capture_output=True, timeout=1200)
        if r.returncode:
            raise RuntimeError(f'{rel}: ' + r.stderr.decode(errors='replace')[-3000:])
        k.write_text(key)
        return o, True, r.stderr

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        res = list(ex.map(one, files))
    return [r[0] for r in res], sum(r[1] for r in res), b''.join(r[2] for r in res)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=str(ROOT/'work/h3'))
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args()
    assert 1 <= a.jobs <= 2, 'at most two compiler processes at once'
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    src = out/'src'
    if src.exists():
        shutil.rmtree(src)
    for sub in ('lib_com', 'lib_dec', 'lib_enc'):
        shutil.copytree(SRC/sub, src/sub)
    for f in ADDED:
        shutil.copyfile(HERE/Path(f).name, src/f)
    patch_hq_lr_dec(src)
    patch_hq_core_dec(src)

    files = sorted((src/'lib_com').glob('*.c')) + sorted((src/'lib_dec').glob('*.c'))
    objs, ncompiled, warnings = compile_all(src, out/'obj', files, a.jobs)
    binary = out/'EVS_dec_h3'
    r = subprocess.run(['nice', '-n', '15', 'gcc', *CFLAGS, *map(str, objs), '-lm', '-o', str(binary)],
                       capture_output=True, timeout=1200)
    (out/'build.log').write_bytes(warnings + b'\n' + r.stdout + b'\n' + r.stderr)
    if r.returncode:
        print(r.stderr.decode(errors='replace')[-4000:])
        raise SystemExit(r.returncode)

    diff = []
    for f in PATCHED:
        diff += difflib.unified_diff((SRC/f).read_text(errors='replace').splitlines(True),
                                     (src/f).read_text(errors='replace').splitlines(True),
                                     'a/' + f, 'b/' + f)
    for f in ADDED:
        diff += difflib.unified_diff([], (src/f).read_text().splitlines(True), '/dev/null', 'b/' + f)
    patch = ''.join(diff)
    (out/'h3.patch').write_text(patch)
    (HERE/'h3.patch').write_text(patch)
    info = dict(
        binary=str(binary.relative_to(ROOT)), binary_sha256=sha(binary),
        source=str(SRC.relative_to(ROOT)), source_files=len(files), cflags=CFLAGS,
        compile='each file: nice -n 15 gcc ' + ' '.join(CFLAGS) + ' -I lib_com -I lib_dec -I lib_enc -c; link: gcc -lm',
        objects_compiled_this_run=ncompiled,
        patched_files=PATCHED, added_files=ADDED,
        reference_sha256={f: sha(SRC/f) for f in PATCHED},
        patched_sha256={f: sha(src/f) for f in PATCHED + ADDED},
        patch_sha256=hashlib.sha256(patch.encode()).hexdigest(),
        gcc=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0],
        spec='HQ music consult memo (docs/consult/) at commit a7dbee1, section "H3 decoder-hook specification"',
        patch=patch)
    (out/'build.json').write_text(json.dumps(info, indent=1) + '\n')
    (HERE/'build.json').write_text(json.dumps(info, indent=1) + '\n')
    print(json.dumps({k: v for k, v in info.items() if k != 'patch'}, indent=1))


if __name__ == '__main__':
    main()
