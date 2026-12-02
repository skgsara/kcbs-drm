"""Replay both complete artist-spectrum profiles from one staged 3205 kHz IQ."""
import argparse
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
spec=spec_from_file_location('clean_music_reception',ROOT/'examples/receiver-control/estimated-music/standalone.py')
stage_tool=module_from_spec(spec)
spec.loader.exec_module(stage_tool)


def run(iq,dream,verified,output):
    expected=json.loads(verified.read_bytes())
    with TemporaryDirectory(prefix='artist-iq-') as temp:
        stage=Path(temp)
        env,setup=stage_tool.stage_runtime(stage,iq,dream,manifest=HERE/'runtime-files.json')
        guard=stage/'guard'
        guard.mkdir()
        (guard/'sitecustomize.py').write_text("""import os,sys
source=os.environ['FORBID_PROJECT']
def check(name,args):
    if name=='import' and args[0].split('.')[0]=='sklearn':raise PermissionError('training libraries excluded')
    if name=='open' and isinstance(args[0],(str,bytes)):
        p=os.path.abspath(os.fsdecode(args[0]))
        if p==source or p.startswith(source+os.sep):raise PermissionError('source checkout excluded')
sys.addaudithook(check)
""")
        env.update(PYTHONPATH=str(guard),FORBID_PROJECT=str(ROOT))
        subprocess.run([sys.executable,'-B','-c',"""import os
try: open(os.path.join(os.environ['FORBID_PROJECT'],'README.md'))
except PermissionError: pass
else: raise RuntimeError('checkout guard unavailable')
try: import sklearn
except PermissionError: pass
else: raise RuntimeError('training-library guard unavailable')
"""],cwd=stage,env=env,check=True)
        media=[str(p.relative_to(stage)) for p in stage.rglob('*') if p.suffix.lower() in ('.wav','.mp3','.flac','.192','.cf32','.cs8','.pcm')]
        if media!=['input.wav']:
            raise ValueError('extra recording in clean stage')
        results={}
        for label,opts in [('3205',[]),('3205-bass',['--bass'])]:
            cmd=[sys.executable,'-B',str((HERE/'receive.py').relative_to(ROOT)),'input.wav',label,'--dream','build/dream-src/dream',*opts]
            subprocess.run(cmd,cwd=stage,env=env,check=True,stdout=subprocess.DEVNULL)
            r=json.loads((stage/label/'report.json').read_bytes())
            only,=r['files']
            actual=stage_tool.digest(stage/label/'music'/only['file'])
            if (r['received_slots']!=1320 or actual!=expected[label]['wav_sha256'][0]
                 or actual!=only['sha256'] or r['iq_sha256']!=stage_tool.IQ_SHA):
                raise ValueError('clean artist-spectrum playback differs')
            results[label]=dict(complete_native_words=1320,wav_sha256=actual,projection_sha256=r['projection_sha256'])
    output.write_text(json.dumps(dict(**setup,sole_recording=media,source_checkout_python_reads_blocked=True,
                                 sklearn_imports_blocked=True,full_replays=results),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('dream',type=Path)
    p.add_argument('verified_receptions',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    run(a.iq,a.dream,a.verified_receptions,a.output)
