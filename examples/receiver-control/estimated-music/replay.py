"""Replay one registered complete IQ capture through the single-command music receiver."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/"work/dec02-spectrum"
DEST=WORK/"estimated-music"
MUSIC=ROOT/"examples/dec01/direct-acoustics/music-error-budget"
CASES=('nov27-3205','nov27-6140','3205','6140','nov19','nov28','nov28-both')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def registry(case):
    scope=case.removesuffix('-both')
    if scope.startswith('nov27-'):
        channel=scope.split('-')[-1]
        pin=read(MUSIC/'result.json')['receivers'][channel]
        old=ROOT/'work/dec01-iq/nov27-research'/('rf-'+channel)
        return old,pin['iq_sha256'],pin['validated_native_projection_sha256']
    pin=read(HERE.parent/'estimated-speech/waveform-replays.json')[scope]
    old=(WORK/'simulcast-validation/receiver-waveform' if scope=='nov28'
         else WORK/'receiver'/(scope+'-waveform'))
    return old,pin['source_sha256'],pin['projection_sha256']


def flags(case):
    options=['--estimate-music']
    if case in ('3205','6140','nov19'):
        options.append('--reacquire')
    if case=='nov19':
        options+=['--sample-rate','912000']
    if case=='nov28-both':
        options.append('--waveform-speech')
    return options


def run(case, root, iq, dream):
    old,expected,_=registry(case)
    prior=read(old/'report.json')
    source=Path(prior['source']) if iq is None else iq.resolve(strict=True)
    binary=Path(prior['dream']) if dream is None else dream.resolve(strict=True)
    if digest(source)!=expected:
        raise ValueError('unexpected raw IQ file for '+case)
    root.mkdir(exist_ok=True,parents=True)
    target=root/case
    if target.exists():
        raise FileExistsError(target)
    cmd=[sys.executable,'-B',str(ROOT/'scripts/receive_drm_iq.py'),str(source),str(target),
         '--dream',str(binary),*flags(case)]
    env={k:v for k,v in os.environ.items() if not k.startswith('KCBS_') and k!='PYTHONPATH'}
    env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    with (root/(case+'.log')).open('x') as out:
        proc=subprocess.run(cmd,cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError((root/(case+'.log')).read_text()[-2500:])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=CASES)
    parser.add_argument('--root',type=Path,default=DEST)
    parser.add_argument('--iq',type=Path)
    parser.add_argument('--dream',type=Path)
    args=parser.parse_args()
    run(args.case,args.root.resolve(),args.iq,args.dream)
