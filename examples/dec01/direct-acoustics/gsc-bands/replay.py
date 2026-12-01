"""Replay the authored noisy Korean GSC control against a traced stock decoder."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from scipy.signal import lfilter

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from build_mask_benchmark import SOURCES, encode, normalise, read_g192, source_audio
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_gsc_envelope import gsc_envelope
from speech_presence_test import write_g192


def prepare(run, cache):
    source = next(s for s in SOURCES if s["name"] == "librivox-ko-hyun-01" and s["split"] == "syn-dev")
    samples, _ = source_audio(source, cache, run)
    speech = samples[:45*32000].astype(float)
    rng = np.random.default_rng(4757)
    sections = []
    for pole in (0, .92):
        noise = lfilter([1], [1, -pole], rng.normal(size=len(speech)))
        noise *= np.sqrt(np.mean(speech**2) / np.mean(noise**2))
        for db in (-7, 2, 10):
            sections.append(speech + noise * 10**(-db/20))
    words, stream = encode(normalise(np.concatenate(sections))[0], run, "authored-noisy")
    write_g192(stream, words, np.ones(len(words), bool))
    return stream


def trace(run, stock, stream):
    src = run / "src"
    shutil.copytree(stock, src)
    path = src / "lib_com/gs_gains.c"
    original = path.read_text()
    marker = "    return mean_4g;"
    begin = original.index("float gsc_gaindec(")
    where = original.index(marker, begin)
    probe = '''    fprintf(stderr, "BANDS %ld", frame);
    for (i = 0; i < 16; i++)
        fprintf(stderr, " %.9g %.9g", old_y_gain[i], y_gainQ[i]);
    fprintf(stderr, "\\n");
'''
    path.write_text("#include <stdio.h>\nextern long frame;\n" + original[:where] + probe + original[where:])
    with (run / "build.log").open("w") as log:
        subprocess.run(["make", "-j4", "EVS_dec", "DEBUG=0", "OPTIM=0"], cwd=src,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    with (run / "decoder.log").open("w") as log:
        subprocess.run([src/"EVS_dec", "-q", "-no_delay_cmp", "16", stream, run/"decoded.pcm"],
                       stdout=subprocess.DEVNULL, stderr=log, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new scratch directory")
    parser.add_argument("--stock-source", type=Path, default=ROOT/"work/ref/evs/src/c-code")
    parser.add_argument("--source-cache", type=Path, default=ROOT/"work/dec01-iq/a1-baseline")
    parser.add_argument("--input-g192", type=Path, help="reuse the authored control stream")
    args = parser.parse_args()
    run = args.out.resolve()
    run.mkdir(parents=True, exist_ok=False)
    stream = args.input_g192.resolve() if args.input_g192 else prepare(run, args.source_cache)
    input_hash = sha256(stream.read_bytes()).hexdigest()
    if input_hash != "9faca68369a79d4e462ed2713b265733c36302241630fcedcd29f9b3c43c0176":
        raise ValueError("authored control differs from the recorded G.192 input")
    trace(run, args.stock_source, stream)
    words, good = read_g192(stream)
    if not good.all():
        raise ValueError("unexpected missing word in the control")
    known = np.zeros_like(words, dtype=bool)
    known[:, PROJECTED_OCTETS] = True
    relative, absolute = gsc_envelope(np.where(known, words, 0), known)
    stock_relative, stock_absolute = np.full_like(relative, np.nan), np.full_like(absolute, np.nan)
    for line in (run/"decoder.log").read_text().splitlines():
        if line.startswith("BANDS "):
            marker, frame, *values = line.split()
            v = np.asarray(values, np.float32).reshape(16, 2)
            stock_relative[int(frame)], stock_absolute[int(frame)] = v[:, 0], v[:, 1]
    report = dict(authored_frames=len(words), g192_sha256=input_hash)
    for name, actual, expected in (("relative", relative, stock_relative), ("absolute", absolute, stock_absolute)):
        observed = np.isfinite(actual)
        if not observed.any():
            raise ValueError(f"no {name} targets")
        np.testing.assert_array_equal(actual[observed], expected[observed])
        report[name] = dict(slots=int(observed.any(axis=1).sum()), exactly_matching_values=int(observed.sum()))
    (run/"report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
