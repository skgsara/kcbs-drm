"""Compile the patched estimator and exercise Dream's native CTimeLinear in RAM."""
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BUILD=ROOT/'work/dec01-iq/dream-offline'
SOURCE=Path('src/dream/src/chanest/ChannelEstimation.cpp')


def recipe(target, source):
    lines=subprocess.check_output(['make','-n','-W',source,target],cwd=BUILD,text=True).splitlines()
    return shlex.split(next(line for line in reversed(lines) if line.startswith('g++ ')))


def run():
    with TemporaryDirectory(dir='/dev/shm') as scratch:
        root=Path(scratch)
        folder=root/'src/chanest'; folder.mkdir(parents=True)
        shutil.copyfile(BUILD/SOURCE,folder/SOURCE.name)
        shutil.copyfile(HERE/'KcbsSymbolAnchor.h',folder/'KcbsSymbolAnchor.h')
        subprocess.run(['patch','-s','-p1','-i',HERE/'same-symbol.patch'],cwd=root,check=True)
        compile=recipe('obj/ChannelEstimation.o',SOURCE)
        compile.insert(1,'-Isrc/dream/src/chanest')
        for src,obj in ((folder/SOURCE.name,root/'channel.o'),(HERE/'test_anchor.cpp',root/'test.o')):
            compile[-1]=str(src); compile[compile.index('-o')+1]=str(obj)
            subprocess.run(compile,cwd=BUILD,check=True)
        link=recipe('dream','obj/main.o'); link[link.index('obj/main.o')]=str(root/'test.o')
        link[link.index('obj/ChannelEstimation.o')]=str(root/'channel.o')
        exe=root/'selftest'; link[link.index('-o')+1]=str(exe)
        subprocess.run(link,cwd=BUILD,check=True)
        subprocess.run([exe],cwd=root,check=True)


if __name__=='__main__':
    run()
