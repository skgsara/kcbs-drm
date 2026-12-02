"""Run the registered broadcast excerpt with a single recording in an isolated runtime."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
SPEC=spec_from_file_location('stage_single_iq',ROOT/'examples/receiver-control/estimated-music/standalone.py')
stage_tool=module_from_spec(SPEC)
SPEC.loader.exec_module(stage_tool)
PCM='d1f3ad446a062b8fbf769236c7fbbdbaa89131ed3163a6d9ce30b47047c7a786'
WAV='8d908063a693d78ff02305936cfcac2fcaa8663a109a6fc3c88242708714dac5'


def main(iq,dream,output):
    manifest=HERE/'runtime-files.json'
    with TemporaryDirectory(prefix='single-iq-bass-',dir='/tmp') as temp:
        stage=Path(temp)
        env,setup=stage_tool.stage_runtime(stage,iq,dream,manifest=manifest)
        guard=stage/'guard'
        guard.mkdir()
        (guard/'sitecustomize.py').write_text("""import os,sys
root=os.environ['SOURCE_CHECKOUT']
def check(event,args):
    if event=='import' and args[0].split('.')[0]=='sklearn':
        raise PermissionError('No training libraries in playback')
    if event=='open' and isinstance(args[0],(str,bytes)):
        path=os.path.abspath(os.fsdecode(args[0]))
        if path==root or path.startswith(root+os.sep):
            raise PermissionError('Original checkout excluded from playback')
sys.addaudithook(check)
""")
        env.update(PYTHONPATH=str(guard),SOURCE_CHECKOUT=str(ROOT))
        verify="""import os
try: open(os.path.join(os.environ['SOURCE_CHECKOUT'],'README.md'))
except PermissionError: pass
else: raise RuntimeError('missing read guard')
try: import sklearn
except PermissionError: pass
else: raise RuntimeError('missing import guard')
"""
        subprocess.run([sys.executable,'-B','-c',verify],cwd=stage,env=env,check=True)
        recordings=[str(p.relative_to(stage)) for p in stage.rglob('*') if p.suffix.lower() in
                    ('.wav','.pcm','.flac','.mp3','.g192','.192','.cs8','.cf32')]
        if recordings!=['input.wav']:
            raise ValueError('Unexpected staged audio or data stream')
        cmd=[sys.executable,'-B',str((HERE/'receive.py').relative_to(ROOT)),'input.wav','play',
             '--dream','build/dream-src/dream','--start-native','2631293400','--seconds','12']
        subprocess.run(cmd,cwd=stage,env=env,check=True,stdout=subprocess.DEVNULL)
        r=json.loads((stage/'play/report.json').read_bytes())
        only,=r['files']
        path=stage/'play'/r['waveform_directory']/only['file']
        with wave.open(str(path)) as s:
            wave_hash=sha256(s.readframes(s.getnframes())).hexdigest()
        if (wave_hash!=PCM or stage_tool.digest(path)!=WAV or r['iq_sha256']!=stage_tool.IQ_SHA or
                r['projection_sha256']!=stage_tool.PROJECTION_SHA or r['received_words']!=600 or
                only['received_ranges']!=[[0,600]] or only['silence_samples']!=0 or only['sha256']!=WAV):
            raise ValueError('Isolated playback differs from the registered single-IQ forecast')
        result=dict(**setup,sole_recording=recordings,source_checkout_python_reads_blocked=True,
                    sklearn_imports_blocked=True,received_words=600,signed_pcm_sha256=PCM,wav_sha256=WAV,
                    iq_sha256=r['iq_sha256'],projection_sha256=r['projection_sha256'],
                    bass_weights_sha256=r['bass_model_sha256'],model_bytes=(stage/HERE.relative_to(ROOT)/'bass-model.npz').stat().st_size)
    with output.open('x') as f:
        f.write(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('dream',type=Path)
    p.add_argument('new_result',type=Path)
    a=p.parse_args()
    main(a.iq,a.dream,a.new_result)
