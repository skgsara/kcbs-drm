"""Replay one raw November 28 IQ in a fresh receiver with source-checkout reads disabled."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
sys.path.insert(0,str(ROOT/'examples/receiver-control/programme-listening'))
import standalone as package

IQ='0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0'


def verify(stage,iq,dream):
    sha=package.staging.digest
    package.staging.IQ_SHA=IQ
    env,receipt=package.staging.stage_runtime(stage,iq,dream,manifest=package.HERE/'runtime-files.json')
    (stage/'input.wav').rename(stage/'input.cf32')
    extra=[HERE/'receive.py',HERE/'gain-calibration.npz',HERE.parents[2]/'generic-pitch/estimate/select_branch.py',
           ROOT/package.GRAPH]
    for f in extra:
        dest=stage/f.relative_to(ROOT)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,dest)
    assert sha(stage/package.GRAPH)==package.GRAPH_SHA
    site=stage/'packages'
    site.mkdir()
    package.packages(site)
    signals=sorted(str(p.relative_to(stage)) for p in stage.rglob('*') if p.suffix.lower() in package.SIGNALS)
    assert signals==['input.cf32']
    (site/'sitecustomize.py').write_text(package.GUARD)
    trace=stage/'entries'
    env.update(PYTHONPATH=str(site),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_ENTRYPOINTS=str(trace),HOME=str(stage))
    probe="import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'],'README.md'))\nexcept PermissionError: pass\nelse: raise RuntimeError('checkout guard inactive')"
    subprocess.run([sys.executable,'-B','-c',probe],cwd=stage,env=env,check=True)
    cmd=[sys.executable,'-B',str((HERE/'receive.py').relative_to(ROOT)),'input.cf32','result',
         '--sample-rate','12000','--dream',str(stage/'build/dream-src/dream')]
    proc=subprocess.run(cmd,cwd=stage,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-4000:])
    entries=trace.read_text().splitlines()
    assert all(entries.count(f)==1 for f in ('receive.py','listen_kcbs_iq.py','receive_drm_iq.py'))
    out=stage/'result'
    r=json.loads((out/'report.json').read_bytes())
    row,=r['files']
    registered=json.loads((HERE/'forecasts.json').read_bytes())['files']['nov28']
    assert r['iq_sha256']==IQ and r['projection_sha256']==registered['direct']
    assert r['consumed_sample_pairs']==3600000 and r['verified_audio_words']==0
    assert row['original_sha256']==registered['baseline'] and sha(out/row['file'])==row['sha256']==registered['arms']['received']['sha256']
    assert row['harmonic_words']==1898 and row['original_harmonic_words']==3150 and row['timeline_slots']==14840
    assert row['received_ranges']==[[0,14840]]
    fs,pcm=wavfile.read(out/row['file'],mmap=True)
    assert fs==32000
    published={}
    for a,b in ((57,76),(95,114)):
        clip=pcm[a*fs:b*fs]
        path=HERE/f'nov28-{a}-{b}-generic-speech.flac'
        sf.write(path,clip,fs,subtype='PCM_16')
        check,rate=sf.read(path,dtype='int16')
        assert rate==fs and np.array_equal(check,clip)
        published[path.name]=sha(path)
    return dict(iq_sha256=IQ,sole_input_signals=signals,extra_runtime={str(p.relative_to(ROOT)):sha(p) for p in extra},
                receiver=receipt,invocations={f:entries.count(f) for f in ('receive.py','listen_kcbs_iq.py','receive_drm_iq.py')},
                guard='Staged Dream libraries and CPython audit hook excluding the original checkout.',
                published_flac=published,output=r)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('dream',type=Path)
    p.add_argument('receipt',type=Path)
    a=p.parse_args()
    with TemporaryDirectory(prefix='kcbs-generic-',dir='/tmp') as stage:
        info=verify(Path(stage),a.iq,a.dream)
    a.receipt.write_text(json.dumps(info,indent=2)+'\n')
