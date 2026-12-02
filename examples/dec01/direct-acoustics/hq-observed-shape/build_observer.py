"""Build passive stock observers for the four ranked spectral fine-gain decisions."""
import argparse
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "work/ref/evs/src/c-code"
TOOL = ROOT / "work/evs_gcc_independent"


def inject(path, source, marker, extra):
    if source.count(marker) != 1:
        raise ValueError(f"Expected one code anchor in {path.name}")
    return source.replace(marker, extra)


def build(tmp, role):
    member = SRC / ("lib_" + role) / ("hq_lr_" + role + ".c")
    text = member.read_text()
    if role == "enc":
        anchor = "        push_indice( st, IND_HQ2_SUBBAND_GAIN, imin, gqbits );"
        output = '''        fprintf(stderr,"E %ld %d %d %d %d %d %d %a %a %a %a\\n", frame, bands, k, k_sort[k], band_start[k_sort[k]], band_end[k_sort[k]], imin, (double)gain_table[0],(double)gain_table[1],(double)Eyy,(double)Exy);'''
        text = inject(member,text,anchor,output+"\n"+anchor)
    else:
        anchor = "        gamma = gain_table[imin];"
        output = '''        {
            float before = 0.0f;
            int positive = 0, negative = 0;
            for (i = band_start[k_sort[k]]; i <= band_end[k_sort[k]]; i++) {
                before += y2[i] * y2[i];
                positive += y2[i] > 0; negative += y2[i] < 0;
            }
            fprintf(stderr,"D %ld %d %d %d %d %d %d %d %a %a %d %d\\n", frame, bands, k, k_sort[k],band_start[k_sort[k]],band_end[k_sort[k]], st->next_bit_pos-1,imin,(double)gain_table[imin],(double)before,positive,negative);
        }'''
        text = inject(member,text,anchor,anchor+"\n"+output)
        anchor = "            y2[i] *= gamma;\n        }"
        output = r'''        {
            float after = 0;
            for (i=band_start[k_sort[k]];i<=band_end[k_sort[k]];i++) after += y2[i]*y2[i];
            fprintf(stderr,"A %ld %d %a\n",frame,k,(double)after);
        }'''
        text = inject(member,text,anchor,anchor+"\n"+output)
    probe = tmp / member.name
    probe.write_text("#include <stdio.h>\nextern long frame;\n"+text)
    sources = sorted((SRC/"lib_com").glob("*.c"))+sorted((SRC/("lib_"+role)).glob("*.c"))
    binary = tmp / ("stock-"+role)
    command=["gcc","-O0","-std=gnu99","-fno-strict-aliasing",
             *["-I"+str(SRC/d) for d in ("lib_com","lib_dec","lib_enc")],
             *[str(probe if f==member else f) for f in sources],"-lm","-o",str(binary)]
    with (tmp/(role+"-build.log")).open("w") as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    return binary


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("role",choices=("enc","dec"))
    a=p.parse_args()
    a.directory.mkdir(exist_ok=True,parents=True)
    build(a.directory.resolve(),a.role)
