"""Validate the direct TCX reader against stock TS 26.443, then count IQ coverage."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_tcx import tcx_envelope_fields


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_trace(stock, work):
    source = stock / "lib_dec/dec_prm.c"
    code = source.read_text()
    old = "                    lsf_msvq_ma_decprm( st, param_lpc, st->core, *coder_type, st->acelp_cfg.midLpc, st->narrowBand, st->sr_core );"
    assert code.count(old) == 1
    code = code.replace(old, """                    int lsf_start = st->next_bit_pos;
""" + old + """
                    if (st->mdct_sw == MODE1 && st->core == TCX_20_CORE && st->total_brate == 13200) {
                        extern long frame;
                        fprintf(stderr,"LPCRANGE %ld %d %d\\n",frame,lsf_start,st->next_bit_pos);
                    }""")
    old = "        /* TCX Gain = 7 bits */\n        prm[j++] = get_next_indice(st, 7);"
    assert code.count(old) == 1
    code = code.replace(old, "        int gain_start = st->next_bit_pos;\n" + old)
    old = "        j += 3;\n\n        /* TCX spectral data */"
    assert code.count(old) == 1
    code = code.replace(old, """
        if (st->mdct_sw == MODE1 && st->total_brate == 13200) {
            extern long frame;
            fprintf(stderr,"TCXHDR %ld %d %d %d %d %d\\n",frame,gain_start,prm[j-2],prm[j-1],st->tcxltp,prm[j]);
        }
""" + old)
    copy = work / source.name
    copy.write_text("#include <stdio.h>\n" + code)
    binary = work / "EVS_dec_trace"
    sources = sorted((stock/"lib_com").glob("*.c")) + sorted((stock/"lib_dec").glob("*.c"))
    command = ["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing",
               *["-I" + str(stock / d) for d in ("lib_com", "lib_dec", "lib_enc")],
               *[str(copy if p == source else p) for p in sources], "-lm", "-o", str(binary)]
    with (work / "build.log").open("wb") as f:
        subprocess.run(command, stdout=f, stderr=f, check=True)
    return binary


def make_control(stock_encoder, work):
    # Seeded chords, slowly changing pitch, noise and percussive onsets. Let
    # the unmodified 13.2 kb/s encoder select modes and syntax autonomously.
    rng = np.random.default_rng(58540)
    t = np.arange(32000) / 32000.
    segments = []
    for sec in range(72):
        f0 = rng.uniform(70., 290.)
        noise = rng.normal(size=len(t))
        if sec % 3 == 0:
            x = np.sin(2*np.pi*f0*t + 4*np.sin(2*np.pi*1.3*t)) * (1 + .4*np.cos(2*np.pi*3*t))
        elif sec % 3 == 1:
            x = np.zeros_like(t)
            for semi in (0, 4, 7, 11):
                for harmonic in (1, 2, 3, 5, 7, 11):
                    x += .32*np.sin(2*np.pi*f0*2**(semi/12)*harmonic*t + rng.uniform(0, 6))/harmonic
            x += .12 * noise * np.exp(-70*np.mod(t, .21))
        else:
            x = .5 * noise * np.exp(-50*np.mod(t, .087)) + .35*np.sin(2*np.pi*790*t)
        segments.append(x)
    pcm = work / "authored.s16le"
    np.clip(np.concatenate(segments)*10000, -32768, 32767).astype("<i2").tofile(pcm)
    stream = work / "authored.192"
    subprocess.run([stock_encoder, "-q", "-max_band", "SWB", "13200", "32", pcm, stream],
                   capture_output=True, check=True)
    return pcm, stream


def check_stock(stock, binaries, work):
    pcm, stream = make_control(binaries / "EVS_cod", work)
    traced = build_trace(stock, work)
    for label, binary in (("trace", traced), ("stock", binaries / "EVS_dec")):
        with (work / (label + ".log")).open("wb") as log:
            subprocess.run([binary, "-q", "32", stream, work / (label + ".pcm")], stdout=log, stderr=log, check=True)
    assert sha(work / "trace.pcm") == sha(work / "stock.pcm")
    serial = np.fromfile(stream, "<u2").reshape(-1, 266)
    assert np.all(serial[:, 0] == 0x6b21) and np.all(serial[:, 1] == 264)
    # Keep only octets actually involved in the reader.
    known = np.zeros(33, dtype=bool)
    known[[0, 5, 6]] = True
    direct = np.zeros((len(serial), 33), dtype=np.uint8)
    direct[:, known] = np.packbits(serial[:, 2:][:, np.repeat(known, 8)] == 0x81, axis=1)
    log = (work / "trace.log").read_text(errors="replace")
    ranges = {int(f): (int(start), int(end)) for f,start,end in re.findall(r"LPCRANGE (\d+) (\d+) (\d+)", log)}
    header = {int(m[0]): tuple(map(int, m[1:])) for m in re.findall(r"TCXHDR (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)", log)}
    indices = np.flatnonzero(direct[:, 0] >= 0xfc)
    assert len(indices) and set(indices) == set(ranges) == set(header)
    layouts, summary, modes = Counter(), Counter(), Counter()
    for frame in indices:
        word = direct[frame]
        start, stop = ranges[frame]
        pos, gain, noise, ltp_allowed, ltp = header[frame]
        assert start in (10, 11) and stop == pos and stop-start == 31 and ltp_allowed == 1
        layouts[(start, pos)] += 1
        modes[f"{word[0]:02x}"] += 1
        f = tcx_envelope_fields(word, known)
        # Confirm the actual early/late interpretation independently of the bounds.
        b5, b6 = int(word[5]), int(word[6])
        if pos == 41:
            assert (gain, noise, ltp) == (b5 & 127, b6 >> 5, (b6 >> 4) & 1)
        else:
            assert (gain, noise, ltp) == (((b5 & 63) << 1) | (b6 >> 7), (b6 >> 4) & 7, (b6 >> 3) & 1)
        for name, value in (("gain_index", gain), ("noise_index", noise)):
            assert f[name + "_low"] <= value <= f[name + "_high"]
            summary[name + "_interval_valid"] += 1
            if name + "_known_mask" in f:
                assert (value & f[name + "_known_mask"]) == f[name + "_known_value"]
                summary[name + "_any_exact_bit"] += 1
            if name in f:
                assert value == f[name]
                summary[name + "_complete"] += 1
        if "noise_filling_factor" in f:
            assert f["noise_filling_factor"] == noise * .75 / 8
        if "ltp_enabled" in f:
            assert f["ltp_enabled"] == ltp
            summary["ltp_flag_valid"] += 1
    return dict(authored_input_sha256=sha(pcm), stream_sha256=sha(stream), pcm_sha256=sha(work / "stock.pcm"),
                total_words=len(direct), tcx_words=len(indices), modes=dict(sorted(modes.items())),
                syntax_layouts={f"{a},{b}": c for (a,b),c in sorted(layouts.items())}, matched=dict(summary),
                stock_source_sha256=sha(stock / "lib_dec/dec_prm.c"))


def census(projection):
    counts = Counter()
    values = {k: Counter() for k in ("gain_index", "noise_index", "ltp_enabled")}
    with np.load(projection, allow_pickle=False) as z:
        words = z["direct_octets"].reshape(-1, 33)
        known = z["direct_octet_mask"].reshape(-1, 33)
        counts["observed_modes"] = int(known[:, 0].sum())
        for word, mask in zip(words[known[:, 0]], known[known[:, 0]], strict=True):
            if word[0] < 0xfc:
                continue
            counts["observed_tcx_modes"] += 1
            f = tcx_envelope_fields(word, mask)
            for name in ("noise_index", "gain_index"):
                if name + "_low" in f:
                    counts[name + "_interval"] += 1
                if name + "_known_mask" in f:
                    counts[name + "_any_exact_bit"] += 1
            for name in values:
                if name in f:
                    values[name][str(f[name])] += 1
                    counts[name + "_complete"] += 1
            if "gain_index_low" in f:
                span = f["gain_index_high"] - f["gain_index_low"]
                if span <= 14:
                    counts["gain_factor_span_le_10db"] += 1
                if span <= 7:
                    counts["gain_factor_span_le_5db"] += 1
    return dict(projection_sha256=sha(projection), counts=dict(counts), complete_field_values=values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    src = ROOT / "work/ref/evs/src/c-code"
    result = dict(stock=check_stock(src, ROOT/"work/evs_gcc_independent", args.work), reception={})
    for khz in (3205, 6140):
        base = ROOT / f"work/dec01-iq/issue4-{khz}"
        for assembly, path in (("primary", base), ("diversity", base/"diversity")):
            result["reception"][f"{khz}_{assembly}"] = census(path/"transport/direct-slots.npz")
    result["implementation_sha256"] = sha(ROOT / "scripts/evs_direct_tcx.py")
    result["verify_sha256"] = sha(Path(__file__))
    with (args.work / "result.json").open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
