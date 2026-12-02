"""Add read-only probes to a separate build of the public TS 26.443 decoder."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STOCK = ROOT / "work/ref/evs/src/c-code"
PROBES = {
    "inov_dec.c": ("void observe_fcb(int,int,int,int,const float*);",
        "    cb_shape( 1, 1, 0, sharpFlag, 0, g1, g2, p_Aq, code, tilt_code, pt_pitch );",
        "    if (!Opt_AMR_WB && coder_type == TRANSITION && L_frame == L_FRAME && "
        "core_brate == ACELP_11k60) observe_fcb(tc_subfr, i_subfr, st->next_bit_pos - nBits, nBits, code);", False),
    "transition_dec.c": ("void observe_impulse(int,int,int,int,int,int,int,int,int,const float*);",
        "    pred_lt4_tc( exc, *T0, *T0_frac, inter4_2, imp_pos, i_subfr );",
        "    if (L_frame == L_FRAME && core_brate == ACELP_11k60) observe_impulse(tc_subfr, i_subfr, "
        "st->next_bit_pos - 13, *T0, *T0_frac, imp_shape, imp_pos, imp_sign, imp_gain, exc + i_subfr);", True),
}


def build(directory):
    patched = {}
    for name, (decl, anchor, report, after) in PROBES.items():
        source = STOCK / "lib_dec" / name
        contents = source.read_text()
        if contents.count(anchor) != 1:
            raise ValueError(f"stock observation point changed: {name}")
        replacement = (anchor, report) if after else (report, anchor)
        patched[source] = directory / name
        patched[source].write_text(decl + "\n" + contents.replace(anchor, "\n".join(replacement)))
    units = [patched.get(p, p) for subdir in ("lib_com", "lib_dec") for p in sorted((STOCK / subdir).glob("*.c"))]
    executable = directory / "observer"
    subprocess.run(["gcc", "-std=gnu99", "-O0", "-fno-strict-aliasing",
                    *["-I" + str(STOCK / d) for d in ("lib_com", "lib_dec", "lib_enc")],
                    *units, HERE / "observe.c", "-Wl,--wrap=read_indices", "-lm", "-o", executable], check=True)
    return executable
