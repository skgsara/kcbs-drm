"""Check midpoint LSF codebook observations against a traced stock EVS decoder."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE.parent), str(ROOT/"scripts")]
from score import SOURCES, create_stream
from evs_direct_lsf import midpoint_lsf_weights
from speech_presence_test import write_g192

VISIBLE = np.arange(33) % 3 != 1


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(stock, run):
    src = run/"src"
    shutil.copytree(stock, src)
    path = src/"lib_dec/lsf_dec.c"
    source = path.read_text()
    marker = "    if( prev_bfi || ( *mid_lsf_int == 1 && bad_spacing ) )"
    if source.count(marker) != 1:
        raise ValueError("unrecognized stock lsf_mid_dec")
    probe = '''    fprintf(stderr,"MID %ld %d %d %d %d", frame, st->next_bit_pos - nb_bits, nb_bits, idx,
            (prev_bfi || (*mid_lsf_int == 1 && bad_spacing)));
    for (j = 0; j < M; ++j) fprintf(stderr," %.9g",ratio[idx*M+j]);
    fprintf(stderr,"\\n");
'''
    path.write_text("#include <stdio.h>\nextern long frame;\n" + source.replace(marker,probe+marker))
    with (run/"build.log").open("w") as log:
        subprocess.run(["make","-j4","EVS_dec","DEBUG=0","OPTIM=0"],cwd=src,stdout=log,
                       stderr=subprocess.STDOUT,check=True)
    return src/"EVS_dec"


def compare(words, good, stream, binary, out):
    known = good[:,None] & VISIBLE[None,:]
    idx, weights = midpoint_lsf_weights(np.where(known,words,0),known)
    log = out.with_suffix(".log")
    with log.open("w") as trace:
        subprocess.run([binary,"-q","-no_delay_cmp","16",stream,out.with_suffix(".pcm")],
                       stderr=trace,stdout=subprocess.DEVNULL,check=True)
    read = set()
    modes, overrides = Counter(), Counter()
    rows = defaultdict(set)
    for line in log.read_text().splitlines():
        if not line.startswith("MID "):
            continue
        _,slot,start,width,selection,fallback,*ratios = line.split()
        i = int(slot)
        if idx[i] < 0:
            continue
        family = int(words[i,0] & 0xfc)
        if i in read or (int(start),int(width),int(selection)) != (43,4 if family==0x58 else 5,int(idx[i])):
            raise ValueError(f"slot {i}: stock field position or index mismatch")
        np.testing.assert_array_equal(weights[i],np.array(ratios,np.float32))
        if int(fallback):
            overrides[f"{family:02X}"] += 1
        modes[f"{family:02X}"] += 1
        rows["voiced" if family==0x58 else "generic"].add(int(idx[i]))
        read.add(i)
    if read != set(np.flatnonzero(idx>=0)):
        raise ValueError("visible readouts and stock accesses differ")
    return dict(frame_slots=len(words),supplied=int(good.sum()),midpoint_matches_by_mode=dict(modes),
                exact_weight_values=len(read)*16, overridden_by_stock_loss_rule=dict(overrides),
                observed_indices={k:sorted(v) for k,v in rows.items()},g192_sha256=digest(stream))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",type=Path,help="new build and trace directory")
    p.add_argument("--cache",type=Path,default=ROOT/"work/dec01-iq/a1-baseline")
    p.add_argument("--stock",type=Path,default=ROOT/"work/ref/evs/src/c-code")
    args=p.parse_args()
    run=args.run.resolve()
    run.mkdir(parents=True,exist_ok=False)
    binary=build(args.stock,run)
    cases={}
    for name,filename,seconds in SOURCES:
        out=run/name
        out.mkdir()
        original=args.cache/"sources"/name/filename
        ref=json.loads((args.cache/(name+".json")).read_bytes())
        if digest(original)!=ref["input_sha256"]:
            raise ValueError(f"{name}: changed development source")
        stream=create_stream(original,seconds,ROOT/"work/evs_gcc_independent/EVS_cod",out)
        if digest(stream)!=ref["encoder_stream_sha256"]:
            raise ValueError(f"{name}: encoded stream differs from the A1 receipt")
        raw=np.fromfile(stream,"<u2").reshape(-1,266)
        if not (np.all(raw[:,0]==0x6b21) and np.all(raw[:,1]==264)):
            raise ValueError("expected complete 264-bit DEV words")
        words=np.packbits(raw[:,2:]==0x81,axis=1)
        good=np.ones(len(words),bool)
        cases[name]=compare(words,good,stream,binary,out/"baseline")
        if name=="librivox-ko-hyun-01":
            good[4::5]=False
            damaged=out/"erasures.192"
            write_g192(damaged,words,good)
            cases["korean_every_fifth_erased"]=compare(words,good,damaged,binary,out/"erasures")
    report=dict(stock_source_sha256={k:digest(args.stock/k) for k in ("lib_dec/lsf_dec.c","lib_com/rom_com.c")},
                reference_decoder_sha256=digest(binary),cases=cases)
    (run/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
