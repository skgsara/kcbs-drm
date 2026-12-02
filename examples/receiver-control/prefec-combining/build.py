"""Apply the research-only observers to a private copy of the prepared Dream tree."""
import argparse
from pathlib import Path
import shutil
import subprocess

HERE=Path(__file__).resolve().parent


def inject(path,needle,new):
    raw=path.read_bytes(); old=needle.encode(); assert raw.count(old)==1,(path,needle)
    path.write_bytes(raw.replace(old,new.encode()))


def build(tree):
    source=tree/'src/dream'; chan=source/'src/chanest/ChannelEstimation.cpp'
    subprocess.run(['patch','--silent','-p1','-i',str(HERE/'anchor/same-symbol.patch')],cwd=source,check=True)
    header=HERE/'anchor/KcbsSymbolAnchor.h'
    assert 'matcFiltFreq' in chan.read_text().split('// KCBS_ANCHORED_LINEAR_READY')[0][-1100:]
    shutil.copyfile(header,chan.parent/header.name)
    tag='    Parameters.Unlock();\n\n    /* Interferer consideration'
    inject(chan,tag,(HERE/'mix.inc').read_text()+'\n'+tag)
    service=source/'src/datadecoding/DataDecoder.cpp'; marker='            int _nb = pvecInputData->Size() / 8;'
    inject(service,marker,(HERE/'service.inc').read_text()+marker)
    subprocess.run(['make','-o','Makefile','-j2','dream'],cwd=tree,check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('copy',type=Path);build(p.parse_args().copy)
