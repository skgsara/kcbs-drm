"""Observe published stock TCX residuals and endpoint LSFs for offline validation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SRC = ROOT / "work/ref/evs/src/c-code"
ACOUSTICS = HERE.parent
PREVIOUS = ACOUSTICS / "tcx-filter-envelope"
STREAMS = {
    "authored": (ROOT / "work/dec01-iq/tcx-observed/authored.192", 0, 3600, 2411, ["-q", "32"]),
    "historical": (ROOT / "work/dec01-iq/tcx-observed/nov27/programme.192", 260, 860, 527,
                   ["-q", "-no_delay_cmp", "16"]),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected source anchor in {path.name}")
    return text.replace(old, new)


def build(out):
    parser = SRC / "lib_dec/lsf_msvq_ma_dec.c"
    vector = SRC / "lib_com/mslvq_com.c"
    decoder = SRC / "lib_dec/lsf_dec.c"
    expected = json.loads((PREVIOUS / "syntax-stock.json").read_text())["hashes"]
    for path in (parser, vector, decoder):
        if digest(path) != expected[path.name]:
            raise ValueError(f"pinned public source changed: {path.name}")
    out.mkdir(parents=True, exist_ok=False)
    anchor = "    return nbits_lpc;\n}\n\n\n/*---------------------------------------------------------------------*\n * lsf_bctcvq_decprm()"
    observe_parse = r"""
    if (st->mdct_sw == MODE1 && core == TCX_20_CORE && st->total_brate == 13200) {
        if (frame >= atol(getenv("TCX_TRACE_FIRST")) && frame < atol(getenv("TCX_TRACE_END"))) {
            trace_tcx_frame = frame;
            fprintf(stderr,"\nT_HEAD %ld %d %d %d %d %d %d %d\n", frame,st->next_bit_pos-nbits_lpc,
                    predmode,mode_lvq,mode_lvq_p,safety_net,bits[stages-1],nbits_lpc);
        }
    }
"""
    extern = "#include <stdio.h>\nextern long frame;\n"
    (out / parser.name).write_text(extern + "long trace_tcx_frame = -1;\n" +
                                   replace(parser, anchor, observe_parse + anchor))
    extern += "extern long trace_tcx_frame;\n"
    anchor = "    return ber_flag;\n}\n\n/*------------------------------------------------------------------------------------------------------------*"
    observe_lattice = r"""
    if (mode == 11 && trace_tcx_frame == frame) {
        fprintf(stderr,"\nT_LATTICE %ld %d %d %d",frame,sf_flag,no_bits,ber_flag);
        for (i=0; i<16; i++) fprintf(stderr," %a",(double)x_lvq[i]);
        fputc('\n',stderr);
    }
"""
    (out / vector.name).write_text(extern + replace(vector, anchor, observe_lattice + anchor))
    anchor = "    /* Update predictor memory */\n    mvr2r( qlsf, mem_AR, M );"
    observe_endpoint = r"""
    if (mode_lvq == 11 && trace_tcx_frame == frame) {
        fprintf(stderr,"\nT_END %ld %d",frame,safety_net);
        for (i=0; i<M; i++) fprintf(stderr," %a",(double)qlsf[i]);
        fputc('\n',stderr);
    }
"""
    (out / decoder.name).write_text(extern + replace(decoder, anchor, observe_endpoint + anchor))
    sources = [p for library in ("lib_com", "lib_dec") for p in sorted((SRC / library).glob("*.c"))]
    binary = out / "EVS_dec"
    with (out / "build.log").open("wb") as log:
        subprocess.run(["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing",
                        *["-I" + str(SRC / lib) for lib in ("lib_com", "lib_dec", "lib_enc")],
                        *[out / p.name if p in (parser, vector, decoder) else p for p in sources],
                        "-lm", "-o", binary], stdout=log, stderr=log, check=True)
    return binary


def parse(log, total):
    records = {}
    for kind, fields in re.findall(r"^T_(HEAD|LATTICE|END) ([^\r\n]+)", log, re.M):
        args = fields.split()
        frame = int(args[0])
        row = records.setdefault(frame, {})
        if kind in row:
            raise ValueError("duplicate observer row")
        if kind == "HEAD":
            start, pred, m0, m1, sf, bits, width = map(int, args[1:])
            if (start not in (10, 11) or (pred, m0, m1, width) != (2, 11, 11, 31)
                    or sf not in (0, 1) or bits != (26 if sf else 30)):
                raise ValueError("unexpected TCX endpoint allocation")
            row[kind] = (sf, start)
        else:
            sf = int(args[1])
            if kind == "LATTICE" and tuple(map(int, args[2:4])) != (26 if sf else 30, 0):
                raise ValueError("unexpected lattice allocation or stock BER")
            values = args[4:] if kind == "LATTICE" else args[2:]
            if len(values) != 16:
                raise ValueError("incomplete stock vector")
            row[kind] = sf, np.array([float.fromhex(a) for a in values], np.float32)
    frames = np.array(sorted(records), dtype=np.int64)
    if len(frames) != total:
        raise ValueError(f"expected {total} TCX frames, observed {len(frames)}")
    start, safe, residual, endpoint = [], [], [], []
    for frame in frames:
        row = records[frame]
        sf, bit = row["HEAD"]
        if sf != row["LATTICE"][0] or sf != row["END"][0]:
            raise ValueError("disagreeing stock predictor branch")
        start.append(bit)
        safe.append(sf)
        residual.append(row["LATTICE"][1])
        endpoint.append(row["END"][1])
    return dict(frames=frames, lpc_start_bit=np.uint8(start), safety_net=np.uint8(safe),
                residual_hz=np.stack(residual), endpoint_hz=np.stack(endpoint))


def observe(work, name):
    import os
    stream, first, end, total, args = STREAMS[name]
    if name == "authored":
        prior = json.loads((PREVIOUS / "syntax-stock.json").read_text())
        expected_stream, expected_pcm = prior["authored_g192_sha256"], prior["stock_pcm_sha256"]
    else:
        prior = json.loads((PREVIOUS / "syntax-on-air.json").read_text())["historical_comparison"]
        expected_stream = prior["g192_sha256"]
        expected_pcm = prior["unmodified_and_observer_pcm_sha256"]
    if digest(stream) != expected_stream:
        raise ValueError("unexpected comparison stream")
    out = work / name
    out.mkdir(parents=True, exist_ok=False)
    log = out / "trace.log"
    pcm = out / "stock.pcm"
    with log.open("wb") as result:
        subprocess.run([work / "build/EVS_dec", *args, stream, pcm], check=True, stdout=result, stderr=result,
                       env=dict(os.environ, TCX_TRACE_FIRST=str(first), TCX_TRACE_END=str(end)))
    if digest(pcm) != expected_pcm:
        raise ValueError("instrumented PCM differs from the original stock decoder")
    arrays = parse(log.read_text(errors="replace"), total)
    if arrays["frames"].min() < first or arrays["frames"].max() >= end:
        raise ValueError("trace escaped comparison interval")
    npz = out / "stock.npz"
    np.savez_compressed(npz, **arrays)
    receipt = dict(control=name, stream_sha256=expected_stream, stock_pcm_sha256=expected_pcm,
                   observer_sha256=digest(work / "build/EVS_dec"), script_sha256=digest(Path(__file__)),
                   frame_window=[first,end], tcx_frames=total, array_file=npz.name, array_sha256=digest(npz))
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="work directory for the observer and validation arrays")
    parser.add_argument("operation", choices=("build", *STREAMS))
    args = parser.parse_args()
    if args.operation == "build":
        build(args.work / "build")
    else:
        observe(args.work, args.operation)
