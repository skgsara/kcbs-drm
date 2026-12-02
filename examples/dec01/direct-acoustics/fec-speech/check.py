"""Compare the received FEC code and its possible classes with a stock decoder trace."""
import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from build_mask_benchmark import read_g192, write_g192
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_fec import FEC_CLASS_OPTIONS, generic_fec_class

STOCK_CLASSES = ("UNVOICED_CLAS", "UNVOICED_TRANSITION", "VOICED_TRANSITION", "VOICED_CLAS", "ONSET", "SIN_ONSET")


def build(run):
    src = run/"src"
    shutil.copytree(ROOT/"work/ref/evs/src/c-code", src)
    path = src/"lib_dec/FEC_clas_estim.c"
    data = path.read_text()
    mark = "        tmpS = (short)get_next_indice( st, FEC_BITS_CLS );"
    end = "                *clas = SIN_ONSET;\n            }"
    if data.count(mark) != 1 or data.count(end) != 1:
        raise ValueError("unexpected reference FEC_clas_estim.c")
    data = data.replace(mark, mark + '\n        fprintf(stderr,"FEC_RAW %ld %d %d\\n",frame,st->next_bit_pos-2,tmpS);')
    data = data.replace(end, end + '\n            fprintf(stderr,"FEC_CLASS %ld %d %d\\n",frame,last_good,*clas);')
    path.write_text("#include <stdio.h>\nextern long frame;\n" + data)
    with (run/"build.log").open("w") as log:
        subprocess.run(["make","-j4","EVS_dec","DEBUG=0","OPTIM=0"],cwd=src,check=True,stdout=log,stderr=subprocess.STDOUT)
    return src/"EVS_dec"


def read_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score(stream, decoder, scratch):
    log = scratch/"decoder.log"
    with log.open("w") as out:
        subprocess.run([decoder, "-q", "-no_delay_cmp", "16", stream, scratch/"stock.pcm"],
                       stdout=subprocess.DEVNULL, stderr=out, check=True)
    words, good = read_g192(stream)
    known = np.zeros_like(words, dtype=bool)
    known[:, PROJECTED_OCTETS] = good[:,None]
    code = generic_fec_class(words, known)
    poisoned = words.copy()
    poisoned[~known] ^= 255
    np.testing.assert_array_equal(generic_fec_class(poisoned, known), code)
    for octet in (0,6):
        partial = known.copy()
        partial[:, octet] = False
        assert np.all(generic_fec_class(words, partial) == -1)
    raw, classes = {}, {}
    for line in log.read_text().splitlines():
        row = line.split()
        if row and row[0] in ("FEC_RAW", "FEC_CLASS"):
            frame, first, last = map(int, row[1:])
            if code[frame] >= 0:
                target = raw if row[0] == "FEC_RAW" else classes
                if frame in target:
                    raise ValueError(f"ambiguous trace at {frame}")
                target[frame] = (first, last)
    assert set(raw) == set(classes) == set(np.flatnonzero(code >= 0))
    counts, emitted, examples, by_mode = Counter(), Counter(), {}, Counter()
    for frame, (offset, observed) in raw.items():
        last_good, actual = classes[frame]
        assert (offset, observed) == (48,int(code[frame]))
        assert STOCK_CLASSES[actual] in FEC_CLASS_OPTIONS[observed]
        predicted = (0, 2 if last_good >= 2 else 1, 5 if last_good <= 0 or last_good == 6 else 3, 4)[observed]
        assert predicted == actual
        key = f"{observed}/{STOCK_CLASSES[actual]}"
        counts[observed] += 1
        emitted[key] += 1
        by_mode[f"{words[frame,0]&252:02X}"] += 1
        examples.setdefault(key, dict(frame=frame, mode=f"{words[frame,0]:02X}",
                                      octet6=f"{words[frame,6]:02X}", preceding_last_good=last_good))
    return dict(frames=len(words), stream_sha256=sha256(stream.read_bytes()).hexdigest(), eligible=len(raw),
                exact_codes=sorted(counts.items()), by_class=dict(emitted), by_mode_prefix=dict(by_mode),
                stock_events=examples)


def reception(path):
    with np.load(path, allow_pickle=False) as z:
        words, mask = z["direct_octets"], z["direct_octet_mask"]
    codes = generic_fec_class(words,mask)
    counts = np.bincount(codes[codes >= 0],minlength=4)
    return dict(projection=str(path), by_code=counts.tolist(), eligible=int(counts.sum()), definite_class=int(counts[0]+counts[3]),
                history_dependent_class=int(counts[1]+counts[2]))


def check_reset(run, decoder, result):
    name = "librivox-ko-hyun-01"
    event = result[name]["stock_events"]["2/VOICED_CLAS"]
    frame = event["frame"]
    words, good = read_g192(run/name/"speech.192")
    directory = run/"reset"
    directory.mkdir()
    stream = directory/"isolated.192"
    write_g192(stream, words[frame:frame+1], good[frame:frame+1])
    value = score(stream, decoder, directory)
    assert value["by_class"] == {"2/SIN_ONSET": 1}
    value.update(source=name, source_frame=frame)
    return value


def check_availability():
    words = np.zeros((256, 4, 33), dtype=np.uint8)
    words[..., 0] = np.arange(256, dtype=np.uint8)[:, None]
    words[..., 6] = np.arange(4, dtype=np.uint8) << 6
    mask = np.zeros_like(words, dtype=bool)
    mask[..., (0, 6)] = True
    expected = np.full((256, 4), -1, dtype=np.int8)
    expected[0x50:0x54] = expected[0x98:0x9c] = np.arange(4)
    np.testing.assert_array_equal(generic_fec_class(words, mask), expected)
    np.testing.assert_array_equal(generic_fec_class(words, np.zeros_like(mask)), -1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--baseline", type=Path, default=ROOT/"work/dec01-iq/a1-baseline")
    parser.add_argument("--projection", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    check_availability()
    run = args.out.resolve()
    run.mkdir(parents=True, exist_ok=False)
    stock = build(run)
    encoder = ROOT/"work/evs_gcc_independent/EVS_cod"
    speech = read_module(HERE.parent/"score.py")
    result = {}
    for name, filename, seconds in speech.SOURCES:
        directory = run/name
        directory.mkdir()
        stream = speech.create_stream(args.baseline/"sources"/name/filename, seconds, encoder, directory)
        result[name] = score(stream, stock, directory)
    synthetic = run/"authored"
    synthetic.mkdir()
    pcm = synthetic/"input.pcm"
    read_module(HERE.parent/"unsharpened-generic/verify.py").authored_audio().tofile(pcm)
    stream = synthetic/"authored.192"
    with (synthetic/"encoder.log").open("w") as log:
        subprocess.run([encoder,"-q","-max_band","SWB","13200","32",pcm,stream],stdout=log,stderr=subprocess.STDOUT,check=True)
    result["authored"] = score(stream,stock,synthetic)
    result["isolated_korean_frame"] = check_reset(run, stock, result)
    classes_seen = {key for value in result.values() for key in value["by_class"]}
    assert classes_seen == {f"{code}/{label}" for code, labels in enumerate(FEC_CLASS_OPTIONS) for label in labels}
    result["reception"] = [reception(p) for p in args.projection]
    (run/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print({k:v["eligible"] for k,v in result.items() if k!="reception"})
