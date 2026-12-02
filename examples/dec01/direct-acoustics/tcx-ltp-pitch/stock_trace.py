"""Compare direct TCX pitch bounds with stock decoder internals on the authored 72 s control."""
import argparse
from collections import Counter
import hashlib
import json
from math import floor, log2
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

PROTOCOL = "5ab9d851e5b85bf067aaff02d56388a04c7f91b4239417c85a68583f822788d6"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(work, source_root):
    source = source_root / "lib_dec/dec_prm.c"
    text = source.read_text()
    gain_anchor = "        /* TCX Gain = 7 bits */\n        prm[j++] = get_next_indice(st, 7);"
    ltp_anchor = "            st->tcxltp_last_gain_unmodified = st->tcxltp_gain;\n            st->tcx_hm_LtpPitchLag ="
    if text.count(gain_anchor) != 1 or text.count(ltp_anchor) != 1:
        raise ValueError("unexpected stock TS 26.443 decoder source")
    text = text.replace(gain_anchor, "        int gain_start = st->next_bit_pos;\n" + gain_anchor)
    text = text.replace(ltp_anchor, """
            if (st->mdct_sw == MODE1 && st->total_brate == 13200 && st->bwidth == SWB) {
                extern long frame;
                fprintf(stderr, "TCLTP %ld %d %d %d %d %d %d %d %d %.9g\\n",
                        frame, gain_start, st->sr_core, prm[j],
                        prm[j] ? prm[j+1] : -1, prm[j] ? prm[j+2] : -1,
                        st->tcxltp_pitch_int, st->tcxltp_pitch_fr, st->pit_res_max,
                        (double) st->tcxltp_gain);
            }
""" + ltp_anchor)
    copy = work / source.name
    copy.write_text("#include <stdio.h>\n" + text)
    binary = work / "EVS_dec_trace"
    files = sorted((source_root / "lib_com").glob("*.c")) + sorted((source_root / "lib_dec").glob("*.c"))
    cmd = ["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing",
           *["-I" + str(source_root / d) for d in ("lib_com", "lib_dec", "lib_enc")],
           *[str(copy if p == source else p) for p in files], "-lm", "-o", str(binary)]
    with (work / "build.log").open("wb") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=log)
    return binary


def direct_inputs(stream):
    serial = np.fromfile(stream, "<u2").reshape(-1, 266)
    if not np.all(serial[:, 0] == 0x6b21) or not np.all(serial[:, 1] == 264):
        raise ValueError("expected fixed-size good G.192 words for the authored control")
    known = np.zeros(33, dtype=bool)
    known[[0, 6]] = True
    words = np.zeros((len(serial), 33), dtype=np.uint8)
    words[:, known] = np.packbits(serial[:, 2:][:, np.repeat(known, 8)] == 0x81, axis=1)
    return words, known


def verify(stream, log):
    words, known = direct_inputs(stream)
    tcx = set(np.flatnonzero(words[:, 0] >= 0xfc))
    seen = set()
    counts = {name: Counter() for name in ("all_per_layout", "enabled_per_layout", "eligible_per_layout",
                                            "eligible_per_mode", "eligible_per_prefix", "eligible_per_ltp_gain_index",
                                            "eligible_per_scientific_octave", "eligible_per_core_rate_hz")}
    mismatches = Counter()
    for line in log.read_text(errors="replace").splitlines():
        if "TCLTP " not in line:
            continue
        row = line.split("TCLTP ", 1)[1].split()
        frame, pos, rate, on, index, gain_index, pitch, frac, resolution = map(int, row[:9])
        gain = float(row[9])
        if frame in seen or frame not in tcx or pos not in (41, 42) or rate != 12800 or resolution != 4:
            raise ValueError("trace parser, frame alignment or core configuration mismatch")
        seen.add(frame)
        layout = {41: "short", 42: "long"}[pos]
        counts["all_per_layout"][layout] += 1
        if on:
            counts["enabled_per_layout"][layout] += 1
        observed = tcx_ltp_pitch_fields(words[frame], known)
        if not observed:
            continue
        counts["eligible_per_layout"][layout] += 1
        counts["eligible_per_mode"][f"{words[frame, 0]:02x}"] += 1
        counts["eligible_per_prefix"][str(words[frame, 6] & 7)] += 1
        counts["eligible_per_ltp_gain_index"][str(gain_index)] += 1
        counts["eligible_per_core_rate_hz"][str(rate)] += 1
        lag = pitch + frac / resolution
        hz = rate / lag
        lo, hi = observed[layout + "_index"]
        lag_lo, lag_hi = observed[layout + "_lag_samples"]
        hz_lo, hz_hi = observed[layout + "_hz"]
        checks = dict(enabled=(on == 1), raw_index=(lo <= index <= hi), lag=(lag_lo <= lag <= lag_hi),
                      hz=(hz_lo <= hz <= hz_hi), stock_gain=(0 <= gain_index <= 3 and gain == (gain_index + 1)*0.625/4))
        if "scientific_pitch_octave" in observed:
            octave = observed["scientific_pitch_octave"]
            checks["octave"] = octave == floor(log2(hz / 16.3515978312874))
            counts["eligible_per_scientific_octave"][str(octave)] += 1
        for name, passed in checks.items():
            mismatches[name] += int(not passed)
    if tcx != seen or any(mismatches.values()) or not counts["eligible_per_layout"]:
        raise ValueError(f"stock pitch/eligibility check failed: {dict(mismatches)}")
    return dict(total_frames=len(words), tcx_frames=len(tcx),
                eligible_frames=sum(counts["eligible_per_layout"].values()),
                mismatches=dict(mismatches), counts={k:dict(sorted(v.items())) for k,v in counts.items()})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True, help="scratch directory for the temporary stock build and PCM")
    p.add_argument("--stream", type=Path, default=ROOT / "work/dec01-iq/tcx-observed/authored.192")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if sha(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("frozen protocol changed")
    prior_path = HERE.parent / "tcx-observed/result.json"
    prior = json.loads(prior_path.read_bytes())["stock"]
    if sha(args.stream) != prior["stream_sha256"]:
        raise ValueError("authored control stream differs from existing published receipt")
    args.work.mkdir(parents=True, exist_ok=True)
    src = ROOT / "work/ref/evs/src/c-code"
    trace_decoder = build(args.work, src)
    for stem, binary in (("trace", trace_decoder), ("stock", ROOT / "work/evs_gcc_independent/EVS_dec")):
        pcm = args.work / (stem + ".pcm")
        with (args.work / (stem + ".log")).open("wb") as log:
            subprocess.run([binary, "-q", "32", args.stream, pcm], check=True, stdout=log, stderr=log)
        if sha(pcm) != prior["pcm_sha256"]:
            raise ValueError(f"{stem} changed decoded audio")
    result = verify(args.stream, args.work / "trace.log")
    result.update(protocol_sha256=PROTOCOL, stream_sha256=sha(args.stream), stock_and_trace_pcm_sha256=prior["pcm_sha256"],
                  source_sha256=sha(src / "lib_dec/dec_prm.c"), decode_params_source_sha256=sha(src / "lib_com/tcx_ltp.c"),
                  prior_control_sha256=sha(prior_path), tracer_sha256=sha(Path(__file__)),
                  reader_sha256=sha(ROOT / "scripts/evs_direct_tcx_pitch.py"))
    with args.out.open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
