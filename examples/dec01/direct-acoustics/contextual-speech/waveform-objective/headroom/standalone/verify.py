"""Replay the complete November 28 speech equalizer with one IQ in a fresh runtime.

Run from the project root using the numerical Python environment. The option
--source-root names a checkout containing the fixed resources being staged.
The result directory receives only the input manifest, trace summary and hashes.
"""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave

AC = Path('examples/dec01/direct-acoustics')
HEAD = AC/'contextual-speech/waveform-objective/headroom'
WORK = Path('work/dec02-spectrum')
PACKAGES = {'vocoder-tools': ['onnxruntime','onnxruntime-1.23.2.dist-info'],
            'contextual-speech/tools': ['onnx','onnx-1.18.0.dist-info','google','protobuf-5.29.5.dist-info']}
PIN = {
    'input.wav': (WORK/'simulcast-validation/6140-iq.wav', '31cbb43ae9d6e196d32fb1a2ead8f5a82d8fbec1e0480540eba31b1133ffd6ff'),
    'xlsr9.onnx': (WORK/'contextual-speech/xlsr9.onnx', 'b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63'),
    str(HEAD/'equalizer.npz'): (HEAD/'equalizer.npz', 'c72dc086c4b7fb7aeff1632aa979d5a8b4d6f375636fb66d846bf34d5aa5aa45'),
    'work/dream-clear-control/dream': (Path('work/dream-clear-control/dream'), '3f24768b2a3075ad8cd4be6ada18dadaf695f69ffbb90b6fd38a175459471a82')
}
MODULES = (HEAD/'replay_iq.py', HEAD/'protection.py', HEAD.parent/'equalize.py', HEAD.parents[1]/'features.py',
           AC/'waveform-speech-objective/estoi.py', AC/'korean-ctc/recognize.py', AC/'neural-vocoder/render.py')
FORECAST = 'a825153cb5379948d0887ba88c341f99746576cf8c002a8896f4c3bfe6d634ce'
BASE = 'b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
FULL = '43adb26e8f772e5fa78a66c8d050a097be3bde2dce1298e2aebf9a0e8de04bf9'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def store(path, d):
    with path.open('x') as f:
        f.write(json.dumps(d,indent=2,sort_keys=True)+'\n')


def links(binary,env):
    raw = subprocess.check_output(['ldd',binary],env=env,text=True)
    if 'not found' in raw:
        raise ValueError('Unresolved shared library')
    return {a[0]:Path(a[2]) for line in raw.splitlines() if len(a:=line.split())>=3 and a[1]=='=>'}


def run(root, out, stage):
    core = root/'examples/receiver-control/estimated-speech/runtime-files.json'
    manifest = json.loads(core.read_bytes())
    if digest(core)!='e6f9c6b3a3062344d5fe17215f577f1f3151fec009017430aec42f37aad365f2' or len(manifest)!=82:
        raise ValueError('Core speech runtime manifest changed')
    files = {n:(Path(n),h) for n,h in manifest.items()}
    files.update({str(m):(m,digest(root/m)) for m in MODULES})
    files.update(PIN)
    for dest,(src,h) in files.items():
        target=stage/dest
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(root/src,target)
        if digest(target)!=h:
            raise ValueError(f'Mismatch for {src}')
    env=dict(PATH=os.defpath, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1',
             OMP_NUM_THREADS='1', LC_ALL='C', HOME=str(stage/'home'), PYTHONPATH=str(stage/'packages'))
    (stage/'home').mkdir()
    binary=stage/'work/dream-clear-control/dream'
    (stage/'lib').mkdir()
    libs={}
    for soname,path in links(binary,env).items():
        if path.resolve().is_relative_to(root):
            dest=stage/'lib'/soname
            shutil.copyfile(path,dest)
            libs[soname]=digest(dest)
    env['LD_LIBRARY_PATH']=str(stage/'lib')
    resolved=links(binary,env)
    if any(p.resolve().is_relative_to(root) for p in resolved.values()):
        raise ValueError('Original checkout leaks into Dream runtime')
    # Stage wheels, excluding any tests, fixture data, tool binaries and model files.
    skip=shutil.ignore_patterns('__pycache__','*.pyc','test','tests','testdata','backend','datasets','examples',
                                '*.onnx','*.pb','*.wav','*.npz','*.npy','*.bin','*.pcm')
    for folder,packages in PACKAGES.items():
        for package in packages:
            shutil.copytree(root/WORK/folder/package,stage/'packages'/package,ignore=skip)
    initial_inputs=sorted(str(p.relative_to(stage)) for p in stage.rglob('*') if p.is_file() and
                          p.suffix.lower() in {'.wav','.pcm','.flac','.mp3','.ogg','.cf32','.cs8','.g192','.onnx'})
    if initial_inputs!=['input.wav','xlsr9.onnx']:
        raise ValueError(f'Unexpected recording or graph {initial_inputs}')
    deps_hash=sha256()
    for p in sorted((stage/'packages').rglob('*')):
        if p.is_file():
            deps_hash.update((str(p.relative_to(stage/'packages'))+' '+digest(p)+'\n').encode())
    inventory={'core_files':len(manifest),'core_manifest_sha256':digest(core),
               'files':{n:h for n,(_,h) in files.items()},'wheel_packages':PACKAGES,
               'wheel_file_set_sha256':deps_hash.hexdigest(),'dream_private_libraries':libs,
               'sole_recording_and_graph':initial_inputs}
    store(out/'runtime-files.json',inventory)
    args=[sys.executable,'-B',str(HEAD/'replay_iq.py'),'input.wav','output','--graph','xlsr9.onnx','--dream',str(binary)]
    # CPython's audit hook applies in every staged Python subprocess. Dream's
    # loader was independently checked with ldd. Native C-library open calls do
    # not all raise Python audit events, so the receipt describes that scope.
    guard = stage/'packages/sitecustomize.py'
    guard.write_text("""import os,sys
root = os.environ['KCB_EXCLUDED_CHECKOUT']
def checked(event,args):
    if event != 'open' or not isinstance(args[0], (str, bytes)):
        return
    target = os.path.abspath(os.fsdecode(args[0]))
    if target == root or target.startswith(root+os.sep):
        raise PermissionError('Original checkout excluded from this stage')
sys.addaudithook(checked)
""")
    env['KCB_EXCLUDED_CHECKOUT']=str(root)
    subprocess.run([sys.executable,'-B','-c',
                    "import os; p=os.path.join(os.environ['KCB_EXCLUDED_CHECKOUT'],'README.md')\n"
                    "try: open(p)\nexcept PermissionError: pass\nelse: raise RuntimeError('missing guard')"],
                   cwd=stage, env=env, check=True)
    with (out/'run.log').open('x') as log:
        subprocess.run(args,check=True,cwd=stage,env=env,stdout=log,stderr=subprocess.STDOUT)
    report=json.loads((stage/'output/report.json').read_bytes())
    row,=report['files']
    rel=stage/'output/receiver/estimated-speech'
    source,=json.loads((rel/'report.json').read_bytes())['files']
    product=stage/'output'/row['file']
    if (digest(product)!=FULL or digest(rel/source['file'])!=BASE or row['sha256']!=FULL or
            row['released_sha256']!=BASE or report['status']!='experimental_estimate' or
            report['consumed_sample_pairs']!=3600000 or report['received_slots']!=14840 or row['samples']!=9497600):
        raise ValueError('Independent single-IQ result differs')
    with wave.open(str(product)) as wav:
        if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes())!=(1,2,32000,9497600):
            raise ValueError('Unexpected delivery format')
        pcm_hash=sha256(wav.readframes(wav.getnframes())).hexdigest()
    forecast=root/WORK/'contextual-speech/waveform-objective/headroom/forecasts.json'
    sealed=json.loads(forecast.read_bytes())['sources']['nov28']
    if digest(forecast)!=FORECAST or [sealed[n]['sha256'] for n in ('source','candidate')]!=[BASE,FULL]:
        raise ValueError('Changed forecast seal')
    store(out/'receipt.json',dict(replay_program_sha256=digest(Path(__file__)),core_manifest_sha256=digest(core),
                                  runtime_manifest_sha256=digest(out/'runtime-files.json'),comparison_forecast_sha256=FORECAST,
                                  final_report=report,full_signed_pcm_sha256=pcm_hash,python_original_checkout_read_guard=True,
                                  guard_scope='CPython audited opens; native Dream libraries verified separately with ldd',
                                  independent_single_iq_matches_frozen_wave=True))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--source-root',type=Path,default=Path.cwd())
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcbs-headroom-',dir='/tmp') as tmp:
        run(a.source_root.resolve(),a.output.resolve(),Path(tmp))
