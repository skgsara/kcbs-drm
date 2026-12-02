"""Prove the published November 27 example from one IQ in a fresh minimal stage."""
import argparse
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
SPEC=spec_from_file_location('reference_clean_dream_stage',ROOT/'examples/receiver-control/estimated-music/standalone.py')
stage_tools=module_from_spec(SPEC);SPEC.loader.exec_module(stage_tools)
WAV='08f5a43c5d44f3caf6fd454d8495565b189e6d291c86a10f8c9dfd32625d5a8f'


def main(iq,dream,output):
    manifest=HERE/'runtime-files.json'
    with TemporaryDirectory(prefix='kcbs-period-',dir='/tmp') as temp:
        stage=Path(temp)
        env,setup=stage_tools.stage_runtime(stage,iq,dream,manifest=manifest)
        # The guard applies to every staged Python process, including the RF
        # receiver. Native dynamic links are checked by stage_runtime's ldd pass.
        guard=stage/'guard';guard.mkdir()
        (guard/'sitecustomize.py').write_text("""import os,sys
root=os.environ['BLOCKED_CHECKOUT']
def audit(name,args):
    if name=='import' and args[0].split('.',1)[0]=='sklearn':
        raise PermissionError('Training library prohibited in clean inference')
    if name=='open' and isinstance(args[0],(str,bytes)):
        p=os.path.abspath(os.fsdecode(args[0]))
        if p==root or p.startswith(root+os.sep):
            raise PermissionError('Original checkout excluded from staged runtime')
sys.addaudithook(audit)
""")
        env.update(PYTHONPATH=str(guard),BLOCKED_CHECKOUT=str(ROOT))
        subprocess.run([sys.executable,'-B','-c',"""import os
try: open(os.path.join(os.environ['BLOCKED_CHECKOUT'],'README.md'))
except PermissionError: pass
else: raise RuntimeError('read guard missing')
try: import sklearn
except PermissionError: pass
else: raise RuntimeError('import guard missing')"""],cwd=stage,env=env,check=True)
        recordings=[str(p.relative_to(stage)) for p in stage.rglob('*') if p.suffix.lower() in ('.wav','.pcm','.flac','.mp3','.g192','.192','.cs8','.cf32')]
        if recordings!=['input.wav']:raise ValueError('Unexpected clean signal inventory')
        cmd=[sys.executable,'-B',str((HERE/'receive.py').relative_to(ROOT)),'input.wav','play',
             '--dream','build/dream-src/dream','--start-native','2631293400','--seconds','12']
        subprocess.run(cmd,cwd=stage,env=env,check=True,stdout=subprocess.DEVNULL)
        ledger=json.loads((stage/'play/report.json').read_bytes())
        item,=ledger['files']
        got=stage_tools.digest(stage/'play/repeat-rate'/item['file'])
        if (got!=WAV or item['sha256']!=WAV or ledger['received_words']!=600 or ledger['tcx_supported_words']!=236
                or ledger['projection_sha256']!=stage_tools.PROJECTION_SHA or ledger['iq_sha256']!=stage_tools.IQ_SHA):
            raise ValueError('Isolated raw reception differs from registered forecast')
        receipt=dict(**setup,sole_recording=recordings,sklearn_import_blocked=True,original_checkout_python_reads_blocked=True,
                     received_words=600,tcx_supported_words=236,received_samples=384000,projection_sha256=ledger['projection_sha256'],
                     iq_sha256=ledger['iq_sha256'],model_sha256=ledger['model_sha256'],wav_sha256=got,
                     track_sha256=ledger['track_sha256'])
    with output.open('x') as f:f.write(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path);p.add_argument('dream',type=Path);p.add_argument('result',type=Path)
    a=p.parse_args();main(a.iq,a.dream,a.result)
