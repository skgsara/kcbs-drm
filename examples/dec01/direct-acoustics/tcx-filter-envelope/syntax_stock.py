"""Check TCX block layouts and residual norm intervals on the existing authored control."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from syntax_bounds import norm_bounds, public_lattice

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SRC = ROOT / "work/ref/evs/src/c-code"
STOCK = ROOT / "work/evs_gcc_independent/EVS_dec"
MANIFEST = HERE.parent / "tcx-observed/result.json"
KNOWN = np.arange(33) % 3 != 1


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch_once(source, needle, replacement):
    if source.count(needle) != 1:
        raise ValueError("cannot anchor the native observer")
    return source.replace(needle, replacement)


def build(work):
    parser = SRC / "lib_dec/lsf_msvq_ma_dec.c"
    vector = SRC / "lib_com/mslvq_com.c"
    needle = "    return nbits_lpc;\n}\n\n\n/*---------------------------------------------------------------------*\n * lsf_bctcvq_decprm()"
    body = """    if (st->mdct_sw == MODE1 && core == TCX_20_CORE && st->total_brate == 13200) {
        extern long frame;
        syntax_frame = frame;
        fprintf(stderr,"SYN %ld %d %d %d %d %d %d %d %d %d\\n", frame,st->next_bit_pos-nbits_lpc,
          predmode,mode_lvq,mode_lvq_p,safety_net,stages,bits[0],bits[stages-1],nbits_lpc);
    }
"""
    (work / parser.name).write_text("#include <stdio.h>\nlong syntax_frame = -1;\n" +
                                    patch_once(parser.read_text(),needle,body + needle))
    needle = "    return ber_flag;\n}\n\n/*------------------------------------------------------------------------------------------------------------*"
    body = """    {
        extern long syntax_frame;
        extern long frame;
        if (mode == 11 && syntax_frame == frame) {
            fprintf(stderr, "RES %ld %d %d %d", frame, sf_flag, no_bits, ber_flag);
            for (i=0;i<8;i++) fprintf(stderr," %.9g", x_lvq[i]);
            fputc('\\n', stderr);
        }
    }
"""
    (work / vector.name).write_text("#include <stdio.h>\n" + patch_once(vector.read_text(),needle,body + needle))
    files = [p for lib in ("lib_com","lib_dec") for p in sorted((SRC/lib).glob("*.c"))]
    binary = work / "EVS_dec"
    cmd = ["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing",
           *["-I" + str(SRC/lib) for lib in ("lib_com","lib_dec","lib_enc")],
           *[work/p.name if p in (parser,vector) else p for p in files], "-lm", "-o", binary]
    with (work / "build.log").open("w") as log:
        subprocess.run(cmd, stdout=log, stderr=log, check=True)
    return binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--stream", type=Path, default=ROOT/"work/dec01-iq/tcx-observed/authored.192")
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    protocol = HERE / "syntax-protocol.md"
    if digest(protocol) != (HERE / "syntax-protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash has changed")
    pinned = json.loads(MANIFEST.read_text())["stock"]
    if digest(args.stream) != pinned["stream_sha256"]:
        raise ValueError("unrecognized control")
    observer = build(args.work)
    pcm = args.work / "observed.pcm"
    with (args.work / "native.log").open("wb") as log:
        subprocess.run([observer, "-q", "32", args.stream, pcm], stdout=log, stderr=log, check=True)
    if digest(pcm) != pinned["pcm_sha256"]:
        raise ValueError("observer PCM differs from prior stock")
    log = (args.work / "native.log").read_text(errors="replace")
    syntax = {}
    for line in re.findall(r"SYN (\d+(?: \d+){9})", log):
        frame, start, pred, mode0, mode1, safe, stages, first, last, width = map(int, line.split())
        expected = (2, 11, 11, 2 if safe else 1, 4 if safe else 30, 26 if safe else 30, 31)
        if (pred,mode0,mode1,stages,first,last,width) != expected or start not in (10,11):
            raise ValueError("unexpected native LPC allocation")
        syntax[frame] = (start, safe, last)
    records = {}
    for row in re.findall(r"RES (\d+ [^\r\n]+)", log):
        frame, safe, width, ber, *v = row.split()
        if int(ber) or len(v) != 8 or (int(safe), int(width)) != syntax[int(frame)][1:]:
            raise ValueError("unexpected native low-eight-dimensional residual")
        if int(frame) in records:
            raise ValueError("multiple residuals supplied for one TCX20 frame")
        records[int(frame)] = np.linalg.norm(np.array(v, dtype=np.float32).astype(np.float64))
    serial = np.fromfile(args.stream,"<u2").reshape(-1,266)[:,2:]
    direct = np.zeros((len(serial),33), np.uint8)
    direct[:,KNOWN] = np.packbits(serial[:,np.repeat(KNOWN,8)] == 0x81,axis=1)
    frames = np.flatnonzero(direct[:,0] >= 0xfc)
    if set(frames) != set(records) or set(frames) != set(syntax):
        raise ValueError("native TCX20 frames do not match direct modes")
    direct = direct[frames]
    tables = public_lattice(SRC/"lib_com/rom_com.c")
    ranges = norm_bounds(direct, np.broadcast_to(KNOWN, direct.shape), tables)
    lo,hi = ranges[:,:,:,0].min(axis=(1,2)), ranges[:,:,:,1].max(axis=(1,2))
    value = np.array([records[f] for f in frames])
    if not ((lo <= value) & (value <= hi)).all():
        raise ValueError("an unconditional norm interval misses the stock residual")
    grouped = Counter()
    for row, f in enumerate(frames):
        start,safe,_ = syntax[f]
        a,b = ranges[row,start-10,safe]
        if not a <= value[row] <= b:
            raise ValueError("conditional norm interval misses the stock residual")
        grouped[f"{['short','long'][start-10]}_{['ar','safety_net'][safe]}"] += 1
    global_max = max(max(t.upper) for t in tables.values())
    def stats(a):
        return dict(zip(("min","median","max"), map(float, np.percentile(a,[0,50,100])), strict=True))
    bound_counts = dict(both_bound_checks=len(frames), unconditional_positive_lower=int((lo>0).sum()),
                        unconditional_upper_reduced=int((hi<global_max).sum()),
                        unconditional_width_reduced=int((hi-lo<global_max).sum()), absolute_max_hz=global_max,
                        unconditional_width_hz=stats(hi-lo), unconditional_upper_hz=stats(hi),
                        unconditional_lower_hz=stats(lo), measured_norm_hz=stats(value))
    report = dict(authored_words=len(serial),tcx_words=len(frames),native_layouts=dict(sorted(grouped.items())),
                  stock_pcm_sha256=digest(pcm),authored_g192_sha256=digest(args.stream),
                  lattice_norm_bounds=bound_counts, hashes={p.name:digest(p) for p in
                  (protocol,Path(__file__),HERE/"syntax_bounds.py",SRC/"lib_com/rom_com.c",SRC/"lib_com/mslvq_com.c",
                   SRC/"lib_dec/lsf_msvq_ma_dec.c",SRC/"lib_dec/lsf_dec.c",SRC/"lib_com/lsf_tools.c")})
    (args.work/"syntax-stock.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
