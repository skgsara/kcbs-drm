"""Trace acoustic transfer filters on complete open development streams."""
from pathlib import Path
import shutil
import subprocess


REL = Path("lib_dec/acelp_core_dec.c")
MARK = "                decod_gen_voic( st, st->L_frame, sharpFlag, Aq, coder_type,"
PROBE = """
                if (st->L_frame == L_FRAME && st->bwidth == SWB &&
                    (coder_type == GENERIC || coder_type == VOICED))
                {
                    static FILE *dump = NULL;
                    int32_t slot = (int32_t) frame;
                    float endpoints[2*(M+1)];
                    if (dump == NULL) dump = fopen("filters.bin", "wb");
                    if (dump == NULL) abort();
                    lsp2a_stab(st->lsp_old, endpoints, M);
                    lsp2a_stab(lsp_new, endpoints + M+1, M);
                    if (fwrite(&slot, sizeof(slot), 1, dump) != 1 ||
                        fwrite(endpoints, sizeof(float), 2*(M+1), dump) != 2*(M+1) ||
                        fwrite(Aq, sizeof(float), 4*(M+1), dump) != 4*(M+1)) abort();
                }
"""


def build(stock, work):
    source = work / "src"
    shutil.copytree(stock, source, ignore=shutil.ignore_patterns("build", "EVS_dec", "EVS_cod"))
    old = (source / REL).read_text()
    if old.count(MARK) != 1:
        raise ValueError("stock synthesis-filter trace point changed")
    includes = "#include <stdlib.h>\n#include <stdio.h>\n#include <stdint.h>\nextern long frame;\n"
    (source / REL).write_text(includes + old.replace(MARK, PROBE + MARK))
    with (work / "build.log").open("w") as log:
        subprocess.run(["make", "-j4", "EVS_dec", "DEBUG=0", "OPTIM=0"], cwd=source,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    return source / "EVS_dec"


def run(decoder, name, stream, work):
    destination = work / name
    destination.mkdir()
    with (destination / "decoder.log").open("w") as log:
        subprocess.run([decoder, "-q", "32", stream, "traced.pcm"], cwd=destination,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    return destination / "filters.bin", destination / "traced.pcm"
