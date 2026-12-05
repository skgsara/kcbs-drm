#!/usr/bin/env python3
"""Build the pointer-at-264 gate decoder (PLAN.md 4.6): a separate copy of the H3 decoder with one extra hook mode.

    python3 examples/dec04/hq-beam/heavy.py --label build-gate -- python3 examples/dec04/hq-beam/build_gate.py

Copies work/h3/src/{lib_com,lib_dec,lib_enc} (the H3-patched EVS 16.3.0 float reference tree; read, never modified) to
work/hq-beam/src-gate and patches the copy by asserted string replacements:

  lib_dec/h3_hook.c  side-record mode 6 ("gate") is accepted. At the lost frame that carries a mode-6 record,
                     h3g_batch() reads every 33-octet word of $H3G_BATCH and runs the unchanged H3 parse h3_parse()
                     on a snapshot of the decoder state for each (class, envelope, p2a and shortening flags,
                     hq2_bit_alloc(), TCQ + fine gains skipped by the post-allocation budget, the stock extension; the
                     state is restored after every word). It writes one record per word to $H3G_OUT:
                     int32 {reason, class, ptr_after_env, ptr_after_flags, bit_budget_pre, bit_budget_after_alloc,
                     ptr_end, bands, length}, then, if $H3G_ENERGIES=1, float32 band_energy[32] (the dequantised band
                     energies, captured directly after band_energy_dequant()). The concealed frame itself is left as
                     stock concealment. No pointer limit applies in mode 6.
  lib_dec/hq_lr_dec.c in mode 6 only: (i) a TRANSIENT word is not refused at the class read but parsed through the same
                     H3 path (configure, envelope, range test, flags, allocation, budget skip; TRANSIENT has no
                     extension), so that the gate is defined for every class a candidate can produce; (ii) bands and
                     band_energy[] are recorded right after band_energy_dequant() and not overwritten later.

Objects: the H3 build's objects (work/h3/obj, compiled -O0 -std=gnu99 -fno-strict-aliasing) are reused for every
source file whose H3 cache key (hash of all headers, flags and the file) is unchanged; the two patched files are
compiled with the same flags. Links work/hq-beam/EVS_dec_gate. Writes work/hq-beam/build-gate.json (binary and patch
SHA-256, reused and compiled objects) and work/hq-beam/gate.patch (diff against work/h3/src).
"""
import difflib
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
H3 = ROOT/'work/h3'
H3SRC = H3/'src'
H3OBJ = H3/'obj'
OUT = ROOT/'work/hq-beam'
SRC = OUT/'src-gate'
OBJ = OUT/'obj-gate'
BIN = OUT/'EVS_dec_gate'
CFLAGS = ['-O0', '-std=gnu99', '-fno-strict-aliasing']    # as examples/dec03/h3/build_h3.py
PATCHED = ['lib_dec/h3_hook.c', 'lib_dec/hq_lr_dec.c']


class Patcher:
    def __init__(self, path):
        self.path = path
        self.t = path.read_text(errors='replace')

    def rep(self, a, b, n=1):
        assert self.t.count(a) == n, (self.path.name, a[:80], self.t.count(a))
        self.t = self.t.replace(a, b)

    def save(self):
        self.path.write_text(self.t)


GATE_FN = r'''
/*--------------------------------------------------------------------------
 * h3g_batch(): hq-beam gate (side-record mode 6). For every 33-octet word of
 * $H3G_BATCH, the unchanged H3 parse on a snapshot of this lost frame's state.
 *--------------------------------------------------------------------------*/

static void h3g_batch( Decoder_State *st, const short output_frame, const short inner_frame )
{
    static H3Ctx hg;
    const char *in = getenv( "H3G_BATCH" ), *out = getenv( "H3G_OUT" );
    int want_e = (int) h3_envlong( "H3G_ENERGIES", 0 );
    FILE *fi, *fo;
    unsigned char word[33];
    float Cbuf[L_FRAME48k];
    long n = 0;
    int k;

    if( in == NULL || out == NULL )
    {
        fprintf( stderr, "H3G: H3G_BATCH and H3G_OUT are required\n" );
        exit( 3 );
    }
    if( output_frame != H3_NFR || inner_frame != H3_NFR || st->bwidth != SWB || st->core != HQ_CORE || st->codec_mode != MODE1 ||
            st->core_brate != HQ_13k20 || st->total_brate != HQ_13k20 )
    {
        fprintf( stderr, "H3G: the hooked frame is not a 13.2 kb/s SWB HQ lost frame\n" );
        exit( 4 );
    }
    set_f( Cbuf, 0.0f, L_FRAME48k );
    fi = fopen( in, "rb" );
    fo = fopen( out, "wb" );
    if( fi == NULL || fo == NULL )
    {
        fprintf( stderr, "H3G: cannot open %s or %s\n", in, out );
        exit( 5 );
    }
    while( fread( word, 1, 33, fi ) == 33 )
    {
        int rec[9];
        float be[H3_BMAX];
        h3_ctx_init( &hg, 6 );
        hg.C = Cbuf;
        hg.seed = 1u;
        h3_parse( st, &hg, word, inner_frame );
        rec[0] = hg.reason;
        rec[1] = hg.clas;
        rec[2] = hg.ptr_after_env;
        rec[3] = hg.ptr_after_flags;
        rec[4] = hg.bit_budget_pre;
        rec[5] = hg.bit_budget_after_alloc;
        rec[6] = hg.ptr_end;
        rec[7] = hg.bands;
        rec[8] = hg.length;
        fwrite( rec, sizeof( int ), 9, fo );
        if( want_e )
        {
            for( k = 0; k < H3_BMAX; k++ )
            {
                be[k] = ( k < hg.bands ) ? hg.band_energy[k] : 0.0f;
            }
            fwrite( be, sizeof( float ), H3_BMAX, fo );
        }
        n++;
    }
    fclose( fi );
    fclose( fo );
    fprintf( stderr, "H3G: %ld words (frame %ld)\n", n, frame );
}

/*--------------------------------------------------------------------------
 * h3_apply(): hq_core_dec() lost-frame branch, directly after hq_ecu()
 *--------------------------------------------------------------------------*/
'''


def patch_hook(src):
    p = Patcher(src/'lib_dec/h3_hook.c')
    p.rep('            if( b[4] > 5 )\n', '            if( b[4] > 6 )\n')
    p.rep('/*--------------------------------------------------------------------------\n'
          ' * h3_apply(): hq_core_dec() lost-frame branch, directly after hq_ecu()\n'
          ' *--------------------------------------------------------------------------*/\n', GATE_FN)
    p.rep('    mode = r->mode;\n    h3_ctx_init( &h, mode );\n',
          '    mode = r->mode;\n    h3_ctx_init( &h, mode );\n\n'
          '    if( mode == 6 )\n    {\n        h3g_batch( st, output_frame, inner_frame );\n        return;\n    }\n')
    p.save()


def patch_lr(src):
    p = Patcher(src/'lib_dec/hq_lr_dec.c')
    p.rep('        if( h3c->mode != 4 && h3c->clas != HQ_NORMAL && h3c->clas != HQ_HARMONIC )\n',
          '        if( h3c->mode != 4 && h3c->clas != HQ_NORMAL && h3c->clas != HQ_HARMONIC && !( h3c->mode == 6 && h3c->clas == HQ_TRANSIENT ) )\n')
    p.rep('        h3c->ptr_after_env = st->next_bit_pos;\n',
          '        h3c->ptr_after_env = st->next_bit_pos;\n'
          '        if( h3c->mode == 6 )\n'
          '        {\n'
          '            h3c->bands = bands;\n'
          '            for( k = 0; k < bands; k++ )\n'
          '            {\n'
          '                h3c->band_energy[k] = band_energy[k];\n'
          '            }\n'
          '        }\n')
    p.rep('            h3c->band_energy[k] = band_energy[k];\n        }\n        if( h3c->reason == H3R_OK )\n',
          '            if( h3c->mode != 6 )\n'
          '            {\n'
          '                h3c->band_energy[k] = band_energy[k];\n'
          '            }\n        }\n        if( h3c->reason == H3R_OK )\n')
    p.save()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def header_hash(src):
    h = hashlib.sha256()
    for f in sorted(src.glob('lib_*/*.h')):
        h.update(f.relative_to(src).as_posix().encode() + b'\0' + f.read_bytes())
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if SRC.exists():
        shutil.rmtree(SRC)
    for sub in ('lib_com', 'lib_dec', 'lib_enc'):
        shutil.copytree(H3SRC/sub, SRC/sub)
    patch_hook(SRC)
    patch_lr(SRC)
    hdr = header_hash(SRC)
    assert hdr == header_hash(H3SRC)
    incs = ['-I' + str(SRC/sub) for sub in ('lib_com', 'lib_dec', 'lib_enc')]
    files = sorted((SRC/'lib_com').glob('*.c')) + sorted((SRC/'lib_dec').glob('*.c'))
    objs, reused, compiled = [], 0, []
    for f in files:
        rel = f.relative_to(SRC)
        o = OBJ/rel.with_suffix('.o')
        o.parent.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(json.dumps([hdr, CFLAGS, sha(f)]).encode()).hexdigest()
        ho, hk = H3OBJ/rel.with_suffix('.o'), H3OBJ/rel.with_suffix('.key')
        if rel.as_posix() not in PATCHED and ho.exists() and hk.exists() and hk.read_text() == key:
            shutil.copyfile(ho, o)
            reused += 1
        else:
            r = subprocess.run(['gcc', *CFLAGS, *incs, '-c', str(f), '-o', str(o)], capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f'{rel}: {r.stderr[-3000:]}')
            compiled.append(rel.as_posix())
        o.with_suffix('.key').write_text(key)
        objs.append(o)
    r = subprocess.run(['gcc', *CFLAGS, *map(str, objs), '-lm', '-o', str(BIN)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-3000:])
    diff = []
    for f in PATCHED:
        diff += difflib.unified_diff((H3SRC/f).read_text(errors='replace').splitlines(True),
                                     (SRC/f).read_text(errors='replace').splitlines(True), 'a/' + f, 'b/' + f)
    patch = ''.join(diff)
    (OUT/'gate.patch').write_text(patch)
    info = dict(binary=str(BIN.relative_to(ROOT)), binary_sha256=sha(BIN), cflags=CFLAGS,
                source=str(H3SRC.relative_to(ROOT)), h3_binary_sha256=sha(H3/'EVS_dec_h3'),
                h3_build_patch_sha256=json.loads((H3/'build.json').read_text())['patch_sha256'],
                patched_files=PATCHED, patched_sha256={f: sha(SRC/f) for f in PATCHED},
                h3_sha256={f: sha(H3SRC/f) for f in PATCHED}, gate_patch_sha256=hashlib.sha256(patch.encode()).hexdigest(),
                objects_reused_from_h3=reused, objects_compiled=compiled, header_hash=hdr,
                gcc=subprocess.run(['gcc', '--version'], capture_output=True, text=True).stdout.splitlines()[0])
    (OUT/'build-gate.json').write_text(json.dumps(info, indent=1) + '\n')
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
