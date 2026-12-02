"""Run each single-IQ receiver independently in a private RAM workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from extract_iq_channel import extract
from resample_iq import convert_stereo

CAPTURES = {'6140': ROOT/'work/captures/6140you.wav', '3205':next((ROOT/'work/captures').glob('*3205*'))}
BASE = ROOT/'work/dream-clear-control'
PIN = '6035dd6666717da690ea669cc166ca45cf6671a6af36f04469fe45c4821d8330'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run(binary, wave, d, profile, mode):
    d.mkdir()
    settings='[Receiver]\nfreqint=2\ntimeint='+str(1 if profile=='wiener' else 0)+'\nmodmetric=0\nmlciter=2\n'
    (d/'Dream.ini').write_text(settings)
    cmd=[str(binary),'-c','6','--sigsrate','48000','-m','1','-f',str(wave),'--mlciter','2']
    env=dict(os.environ,QT_QPA_PLATFORM='offscreen',DREAM_FILE_OFFLINE='1',KCBS_DUMP_MSC=str(d/'msc.bin'),
             KCBS_ANCHOR_LOG=str(d/'anchor.log'),KCBS_PREFEC_LOG=str(d/'mix.log'), KCBS_PREFEC_SERVICE=str(d/'service.tsv'),
             KCBS_PREFEC_MIX=str(mode),KCBS_SIGNALLING_BITS=str(d/'signalling.bin'))
    with (d/'dream.log').open('wb') as f:
        subprocess.run(cmd,cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=500,check=True)
    assert b'Reached end of input in offline mode.' in (d/'dream.log').read_bytes() and (d/'msc.bin').stat().st_size>0
    print(d.parent.name,d.name,(d/'msc.bin').stat().st_size,digest(d/'msc.bin'),flush=True)


def prep(path):
    original=BASE/'dream'; sources={}
    for name,src in CAPTURES.items():
        d=path/name; d.mkdir(); m=sf.info(src); inwave=src
        if m.samplerate!=12000:
            inwave=d/'channel.wav'; channel=extract(src,inwave,0.)
            assert channel['source_frames']==m.frames
        info=sf.info(inwave); wave=d/'iq48.wav'
        n=convert_stereo(inwave,wave,info.samplerate,48000,0,info.frames)
        sources[name]=dict(input=src.relative_to(ROOT).as_posix(),source=digest(src),source_frames=m.frames,source_rate=m.samplerate,
                           input48=digest(wave),frames48=n,source_binary=digest(original))
        for profile in ('wiener','linear'):
            run(original,wave,d/('stock-'+profile),profile,0)
    (path/'sources.json').write_text(json.dumps(sources,indent=2)+'\n')


def fork(path):
    build=path/'build'; shutil.copytree(BASE,build,symlinks=True)
    subprocess.run([sys.executable,str(HERE/'build.py'),str(build)],check=True)
    for name in CAPTURES:
        d=path/name; wave=d/'iq48.wav'
        for profile in ('wiener','linear'):
            control=d/('control-'+profile); run(build/'dream',wave,control,profile,0)
            assert (d/('stock-'+profile)/'msc.bin').read_bytes()==(control/'msc.bin').read_bytes()
        run(build/'dream',wave,d/'mixed','wiener',1)
    subprocess.run([sys.executable,str(HERE/'score.py'),str(path)],check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);args=p.parse_args()
    assert digest(HERE/'protocol.md')==PIN
    root=args.directory.resolve();root.mkdir(mode=0o700,exist_ok=False)
    prep(root)
    fork(root)
