"""Replay either registered musical audition from an isolated, hashed, one-recording stage."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
CASES = {
    'c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c': (
        'input.wav', [], 360000, 1320, 2631293280,
        '4fe3a23bdc18060ec14474971b16689e0759ba97b5b22ed9081dc3a933e1a60d'),
    'ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042': (
        'input.cs8', ['--sample-rate','912000','--reacquire','--start-native','2597253360','--words','300'],
        62746880, 300, 2597253360,
        'e250e8525745b541aaf651e0cd4e7d05ce960d6355cca2239c2436b4b067ae01')
}

def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()

def dependencies(binary, env):
    listing = subprocess.check_output(['ldd', binary], env=env, text=True)
    if 'not found' in listing:
        raise ValueError('Unresolved native shared library')
    return {line[0]:Path(line[2]).resolve() for row in listing.splitlines()
            if len(line:=row.split()) >= 3 and line[1] == '=>'}

def stage_runtime(stage, iq, dream, input_name):
    manifest = HERE/'runtime-files.json'
    files = json.loads(manifest.read_bytes())
    for key, fingerprint in files.items():
        dest = stage/key
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/key,dest)
        if digest(dest) != fingerprint:
            raise ValueError(f'Dependency changed: {key}')
    native = stage/'build/dream-src/dream'
    native.parent.mkdir(parents=True)
    shutil.copy2(dream, native)
    shutil.copyfile(iq, stage/input_name)
    env = dict(PATH=os.defpath, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1', LC_ALL='C')
    libs = stage/'lib'
    libs.mkdir()
    private = {}
    for name, source in dependencies(native,env).items():
        if source.is_relative_to(ROOT):
            shutil.copyfile(source,libs/name)
            private[name] = digest(libs/name)
    env['LD_LIBRARY_PATH'] = str(libs)
    resolved = dependencies(native,env)
    if any(p.is_relative_to(ROOT) for p in resolved.values()) or any(resolved[k] != libs/k for k in private):
        raise ValueError('A native project dependency is outside the clean stage')
    guard = stage/'guard'
    guard.mkdir()
    (guard/'sitecustomize.py').write_text("""import os, sys
project = os.environ['SOURCE_CHECKOUT']
def rule(event, arguments):
    if event == 'open' and isinstance(arguments[0], (str,bytes)):
        path = os.path.realpath(os.fsdecode(arguments[0]))
        if path == project or path.startswith(project+os.sep):
            raise PermissionError('original checkout read blocked')
    if event == 'import' and arguments[0].split('.')[0] == 'sklearn':
        raise PermissionError('training dependency blocked')
sys.addaudithook(rule)
""")
    env.update(PYTHONPATH=str(guard),SOURCE_CHECKOUT=str(ROOT))
    subprocess.run([sys.executable,'-B','-c',"""import os
for fn in [lambda: open(os.path.join(os.environ['SOURCE_CHECKOUT'],'README.md')), lambda: __import__('sklearn')]:
    try: fn()
    except PermissionError: pass
    else: raise RuntimeError('guard check failed')
"""], env=env, cwd=stage,check=True)
    audio_suffixes = {'.wav','.flac','.mp3','.cf32','.cs8','.pcm','.192'}
    media = [str(p.relative_to(stage)) for p in stage.rglob('*') if p.suffix in audio_suffixes]
    if media != [input_name]:
        raise ValueError('Expected just the single registered IQ recording')
    return env, dict(receiver_files=len(files),runtime_manifest_sha256=digest(manifest),
        sole_recording=input_name, original_checkout_python_reads_blocked=True,
        sklearn_imports_blocked=True, dream_sha256=digest(native),private_dream_libraries_sha256=private)

def check(iq, dream):
    pin = digest(iq)
    name, opts, pairs, frames, first, expected = CASES[pin]
    with TemporaryDirectory(prefix='physical-switch-',dir='/tmp') as temporary:
        stage = Path(temporary)
        env, result = stage_runtime(stage, iq, dream, name)
        if digest(stage/name) != pin:
            raise ValueError('Staged IQ recording differs')
        command = [sys.executable,'-B',str((HERE/'receive.py').relative_to(ROOT)),name,'out',*opts]
        completed = subprocess.run(command,cwd=stage,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if completed.returncode:
            raise RuntimeError(completed.stdout[-3000:])
        saved = stage/'out'
        rx = json.loads((saved/'report.json').read_bytes())
        service = json.loads((saved/rx['native_report']).read_bytes())
        entry, = rx['files']
        audio = saved/'music'/entry['file']
        native_first = entry['first_native_tick']*20+entry['first_slot']
        with wave.open(str(audio)) as stream:
            fmt = (stream.getnchannels(),stream.getsampwidth(),stream.getframerate(),stream.getnframes())
            signed_pcm = sha256(stream.readframes(stream.getnframes())).hexdigest()
        if ({s['service_id'] for s in service['services']} != {'A00002'}
                or service['audio']['supplied_words'] != 0 or rx['source_sha256'] != pin
                or rx['consumed_sample_pairs'] != pairs or fmt != (1,2,32000,frames*640)
                or rx['estimated_samples'] != frames*640 or entry['received_ranges'] != [[0,frames]]
                or rx['silence_samples'] != 0 or native_first != first or rx['received_words'] != frames
                or signed_pcm != expected or digest(audio) != entry['sha256']):
            raise ValueError('Clean-stage reception differs from the registered signed forecast')
        result.update(iq_sha256=pin,consumed_iq_pairs=pairs,native_projection_sha256=rx['projection_sha256'],
            verified_audio_words=0,complete_radio_words=rx['full_complete_words'],estimated_native_origin=first,
            estimated_words=frames,estimated_samples=frames*640,silence_samples=rx['silence_samples'],
            rail_samples=entry['pcm_rail_samples'],wav_sha256=entry['sha256'],signed_pcm_sha256=signed_pcm)
        return result

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path)
    parser.add_argument('dream',type=Path)
    parser.add_argument('result',type=Path)
    args = parser.parse_args()
    receipt = check(args.iq,args.dream)
    with args.result.open('x') as fd:
        json.dump(receipt,fd,indent=2,sort_keys=True)
        fd.write('\n')
