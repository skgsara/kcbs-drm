"""Stage all release blobs from Git and run one graph-free Daegu listening command."""
from collections import Counter
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
COMMIT="36598a1211498308b5554d28d75f805fb3818dc8"
MANIFEST="examples/receiver-control/programme-listening/runtime-files.json"
SEAL="33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871"
SRC=ROOT/"recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav"
SOURCE_SHA="11b057d569cfc2e803d6bf1799c99f12693f56aa36cf7bb47d09a47267633beb"
GUARD=ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/isolated"
LOGS=ROOT/"work/dec02-spectrum/narrow-runtime"


def sha(path):
    with path.open("rb") as f:return file_digest(f,"sha256").hexdigest()


def release_blob(name,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("wb") as dest:
        subprocess.run(["git","-C",str(ROOT),"cat-file","blob",COMMIT+":"+name],stdout=dest,check=True)


def run(stage):
    start=time.monotonic()
    manifest=stage/"runtime-files.json"
    release_blob(MANIFEST,manifest)
    assert sha(manifest)==SEAL
    files=json.loads(manifest.read_bytes())
    for name,pin in files.items():
        release_blob(name,stage/name)
        assert sha(stage/name)==pin
    assert len(files)==120
    iq=stage/"input.wav"
    shutil.copyfile(SRC,iq)
    assert sha(iq)==sha(SRC)==SOURCE_SHA
    binary=stage/"build/dream-src/dream"
    binary.parent.mkdir(parents=True)
    native=ROOT/"work/dream-clear-control/dream"
    shutil.copy2(native,binary)
    lib=stage/"lib"
    lib.mkdir()
    libraries={}
    for line in subprocess.check_output(["ldd",str(native)],text=True).splitlines():
        fields=line.split()
        if len(fields)>=3 and fields[1]=="=>" and Path(fields[2]).is_relative_to(ROOT):
            dest=lib/fields[0]
            shutil.copy2(fields[2],dest)
            libraries[fields[0]]=sha(dest)
    assert len(libraries)==5
    hooks=stage/"guard";hooks.mkdir()
    (hooks/"sitecustomize.py").write_text((GUARD/"sitecustomize.py").read_text()+"""
class BlockGraph:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'onnx', 'onnxruntime'} or fullname == 'google.protobuf':
            raise ModuleNotFoundError('Graph excluded from bundled release replay')
sys.meta_path.insert(0,BlockGraph())
""")
    code=hooks/"guard.c"
    code.write_bytes((GUARD/"open_guard.c").read_bytes().replace(b'"input.cf32"',b'"input.wav"'))
    guard=lib/"guard.so"
    (stage/"tmp").mkdir()
    clean=dict(PATH=os.defpath,LC_ALL="C",HOME=str(stage),TMPDIR=str(stage/"tmp"),
               PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    subprocess.run(["cc","-shared","-fPIC","-O2","-o",str(guard),str(code),"-ldl"],env=clean,check=True)
    env=dict(clean,PYTHONPATH=str(hooks),LD_PRELOAD=str(guard),LD_LIBRARY_PATH=str(lib),
             KCBS_STAGE=str(stage),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_GRAPH=str(stage/".absent"),
             KCBS_ENTRIES=str(stage/"entries"),KCBS_OPEN_LOG=str(stage/"opens"))
    probe="""import ctypes, os, sys
c=ctypes.CDLL(None,use_errno=True)
c.fopen.argtypes=[ctypes.c_char_p,ctypes.c_char_p]
c.fopen.restype=ctypes.c_void_p
for path in sys.argv[1:]:
    try: open(path,'rb')
    except PermissionError: pass
    else: raise RuntimeError(path)
    assert not c.fopen(os.fsencode(path),b'rb') and ctypes.get_errno()==13
for mod in ('onnx','onnxruntime','google.protobuf'):
    try: __import__(mod)
    except ModuleNotFoundError as exc: assert 'Graph excluded' in str(exc)
    else: raise RuntimeError(mod)
"""
    probes=[str(SRC),str(ROOT/"work/original-iq-listening/member-3205-music.flac"),str(ROOT/"models/kcbs-korean-acoustic-layer9.onnx")]
    subprocess.run([sys.executable,"-B","-c",probe,*probes],cwd=stage,env=env,check=True)
    assert len((stage/"opens").read_text().splitlines())==len(probes)
    (stage/"opens").unlink()
    args=["scripts/listen_kcbs_iq.py","input.wav","out","--recover-sample-clock","--station-speech","--bundled-pitch","--stable-music"]
    began=time.monotonic()
    print("Starting 120-file release, full Daegu IQ.",flush=True)
    command_log=LOGS/"march-clock-command.log"
    with command_log.open("wb") as log:
        proc=subprocess.Popen([sys.executable,"-B",*args],cwd=stage,env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.wait():
            raise RuntimeError(command_log.read_text()[-5000:])
    entries=(stage/"entries").read_text().splitlines()
    assert entries.count("listen_kcbs_iq.py")==1 and entries.count("receive_drm_iq.py")==1
    lines=[r.split("\t") for r in (stage/"opens").read_text().splitlines()]
    assert not any(r[0]=="DENY" or r[1]=="graph" for r in lines)
    events=Counter((r[0],r[1]) for r in lines)
    assert events["ALLOW","input"] and events["ALLOW","weights"] and all(sha(stage/k)==v for k,v in files.items())
    receipt=dict(commit=COMMIT,manifest=SEAL,pinned_files=len(files),pinned_bytes=sum((stage/k).stat().st_size for k in files),
                 input_sha256=sha(iq),original_source=str(SRC.relative_to(ROOT)),argv=["python","-B",*args],
                 duration_wall_seconds=round(time.monotonic()-began,3),staging_seconds=round(began-start,3),process_entries=entries,
                 native_open_counts={"/".join(k):v for k,v in sorted(events.items())},only_recording="input.wav",
                 excluded_graph_imports=["onnx","onnxruntime","google.protobuf"],preflight_denials=probes,
                 native_guard_sha=sha(code),python_guard_sha=sha(hooks/"sitecustomize.py"),native_dream_sha=sha(binary),
                 native_libraries=libraries,stage_code_sha=sha(Path(__file__)))
    (stage/"flight.json").write_text(json.dumps(receipt))
    for retained, name in (("flight.json","flight"),("out/report.json","listening"),("out/radio/report.json","native")):
        shutil.copyfile(stage/retained,LOGS/("march-clock-"+name+".json"))
    print("Normal March listener finished, verifying exports and all native witnesses.",flush=True)
    verifier=HERE/"verify.py"
    for attempt in range(4):
        mtime=verifier.stat().st_mtime_ns if verifier.is_file() else 0
        if mtime and subprocess.run([sys.executable,"-B",str(verifier),str(stage)],cwd=ROOT).returncode==0:
            return
        print("Keeping RAM delivery while verifying the audit.",flush=True)
        deadline=time.monotonic()+600
        while (not verifier.is_file() or verifier.stat().st_mtime_ns==mtime) and time.monotonic()<deadline:
            time.sleep(2)
        if time.monotonic()>=deadline:raise RuntimeError("audit needs repair")
    raise RuntimeError("could not verify isolated output")


if __name__=="__main__":
    scratch_root=Path(os.environ.get("KCBS_MARCH_STAGE","/dev/shm"))
    scratch_root.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="kcbs-final-march-",dir=scratch_root) as scratch:
        run(Path(scratch))
