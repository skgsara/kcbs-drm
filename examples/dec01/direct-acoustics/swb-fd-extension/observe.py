"""Obtain the unmodified float decoder's index and envelope values in one build."""
import argparse
import json
import subprocess
from hashlib import file_digest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
STOCK = ROOT / "work/ref/evs/src/c-code"
WORK = ROOT / "work/dec02-spectrum/swb-fd-extension"
REGISTER = HERE.parent / "transition-tbe/stock.json"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def sources():
    registration = json.loads(REGISTER.read_bytes())["sources"]
    for name, rec in registration.items():
        if name == "kss":
            stream = ROOT / "work/dec02-spectrum/kss-readback-labelled/speech.192"
        elif name == "fleurs":
            stream = ROOT / "work/dec02-spectrum/korean-readback/bandwidth-control/forced/speech.192"
        else:
            stream = ROOT / "work/dec02-spectrum/speaker-diversity/holdouts" / name / "speech.192"
        if digest(stream) != rec["full_stock_stream_sha256"]:
            raise ValueError(f"unregistered authored input {name}")
        yield name, stream, rec["stock_pcm_s16le_sha256"]


def build(out):
    code = STOCK / "lib_dec/swb_bwe_dec.c"
    raw = code.read_text()
    substitutions = {
        "    short nb_bits[6];": """    short nb_bits[6];
    int start = st->next_bit_pos;
    int tindex[4] = {-1,-1,-1,-1};
""",
        "            SWB_tenv[n_band] = (float)(1 << index);": """            tindex[n_band] = index;
            SWB_tenv[n_band] = (float)(1 << index);""",
        "    return mode;\n}\n\n/*-------------------------------------------------------------------*\n * swb_bwe_dec()": """    if (core == ACELP_CORE && st->extl == SWB_BWE && st->total_brate == ACELP_13k20 && !st->bfi && !st->rf_flag) {
        fprintf(stderr,"FDENV %ld %d %d %d %d", frame, start, st->next_bit_pos, mode, st->bws_cnt1);
        for (int i=0;i<4;i++) fprintf(stderr," %d", tindex[i]);
        for (int i=0;i<5;i++) fprintf(stderr," %d", (mode==1 && i>=2)?-1:indice[i]);
        for (int i=0;i<14;i++) fprintf(stderr," %a", (mode==1 && i>=4)?0.0:(double)SWB_fenv[i]);
        fputc(10, stderr);
    }
    return mode;
}

/*-------------------------------------------------------------------*
 * swb_bwe_dec()""",
    }
    for anchor, replacement in substitutions.items():
        if raw.count(anchor) != 1:
            raise ValueError("stock source changed: " + anchor)
        raw = raw.replace(anchor, replacement)
    instrumented = out / code.name
    instrumented.write_text("#include <stdio.h>\nextern long frame;\n" + raw)
    units = [instrumented if p == code else p for sub in ("lib_com", "lib_dec")
             for p in sorted((STOCK / sub).glob("*.c"))]
    executable = out / "observer"
    subprocess.run(["gcc","-std=gnu99","-O0","-fno-strict-aliasing",
                    *["-I"+str(STOCK/sub) for sub in ("lib_com","lib_dec","lib_enc")],
                    *units, "-lm", "-o", executable], check=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK)
    args = parser.parse_args()
    out = args.work.resolve()
    out.mkdir(parents=True, exist_ok=True)
    executable = build(out)
    for name, stream, expected_pcm in sources():
        with (out / (name+".log")).open("w") as log:
            subprocess.run([executable,"-q","32",stream,out / (name+".pcm")],
                           stdout=subprocess.DEVNULL, stderr=log, check=True)
        if digest(out / (name+".pcm")) != expected_pcm:
            raise ValueError("instrumented PCM differs for "+name)


if __name__ == "__main__":
    main()
