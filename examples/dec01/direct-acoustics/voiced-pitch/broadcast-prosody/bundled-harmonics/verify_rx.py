"""Reproduce the whole graph-free listener from one original CF32 in an isolated release tree."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
PUBLIC=ROOT/"examples/receiver-control/programme-listening/runtime-files.json"
IQ="0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
GUARD=r"""import sys, os
class ExcludeGraph:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'onnx', 'onnxruntime'}:
            with open(os.environ['NO_ONNX_LOG'], 'a') as log:
                log.write(fullname+'\n')
            raise ModuleNotFoundError('ONNX deliberately unavailable in graph-free replay')
sys.meta_path.insert(0, ExcludeGraph())
root=os.environ['NO_CHECKOUT']
def audit(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        p=os.path.realpath(os.fsdecode(args[0]))
        if p==root or p.startswith(root+os.sep):
            raise PermissionError('Original checkout unavailable to receiver')
sys.addaudithook(audit)
if sys.argv and sys.argv[0].endswith('.py'):
    with open(os.environ['ENTRIES'],'a') as f:
        f.write(os.path.basename(sys.argv[0])+'\n')
"""
def sha(path):
    with Path(path).open("rb") as stream:return file_digest(stream,"sha256").hexdigest()

def link(src,dst):
    try:os.link(src,dst)
    except OSError:shutil.copy2(src,dst)

def libs(binary,env):
    result=subprocess.check_output(["ldd",binary],env=env,text=True)
    assert "not found" not in result
    return {r[0]:Path(r[2]).resolve() for line in result.splitlines() if len(r:=line.split())>2 and r[1]=="=>"}

def verify(stage,iq,dream):
    manifest_hash=sha(PUBLIC)
    files=json.loads(PUBLIC.read_bytes())
    actual={}
    for key,pin in files.items():
        original=ROOT/key
        p=stage/key;p.parent.mkdir(parents=True,exist_ok=True)
        if key.endswith(".py"):shutil.copy2(original,p)
        else:link(original,p)
        actual[key]=sha(p)
        if actual[key]!=pin:
            raise ValueError("Unexpected runtime fingerprint: "+key)
    binary=stage/"build/dream-src/dream"
    binary.parent.mkdir(parents=True)
    link(dream,binary)
    link(iq,stage/"input.cf32")
    assert sha(stage/"input.cf32")==IQ
    libdir=stage/"lib";libdir.mkdir()
    env=dict(PATH=os.defpath,LC_ALL="C",HOME=str(stage),PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
             OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",LD_LIBRARY_PATH=str(libdir),
             NO_ONNX_LOG=str(stage/"blocked"),ENTRIES=str(stage/"entries"),NO_CHECKOUT=str(ROOT),PYTHONPATH=str(stage/"guard"))
    private={}
    for name,src in libs(binary,env).items():
        if src.is_relative_to(ROOT):
            link(src,libdir/name);private[name]=sha(libdir/name)
    assert all(libs(binary,env)[name]==libdir/name for name in private)
    g=stage/"guard";g.mkdir();(g/"sitecustomize.py").write_text(GUARD)
    signals=sorted(str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file() and p.suffix.lower() in
              {".cf32",".cs8",".wav",".flac",".pcm",".mp3",".g192",".ogg",".onnx"})
    assert signals==["input.cf32"]
    probe="import os,importlib\nfor k in ('onnxruntime','onnx'):\n try: importlib.import_module(k)\n except ModuleNotFoundError: pass\n else: raise RuntimeError('graph dependency visible')\ntry: open(os.environ['NO_CHECKOUT']+'/README.md')\nexcept PermissionError: pass\nelse: raise RuntimeError('original repo visible')"
    subprocess.run([sys.executable,"-B","-c",probe],cwd=stage,env=env,check=True)
    denied=(stage/"blocked").read_text().splitlines()
    assert denied==["onnxruntime","onnx"]
    args=["scripts/listen_kcbs_iq.py","input.cf32","out","--sample-rate","12000","--bundled-pitch"]
    with (stage/"run.log").open("w") as log:
        proc=subprocess.run([sys.executable,"-B",*args],cwd=stage,env=env,stdout=log,stderr=subprocess.STDOUT)
    if proc.returncode:raise RuntimeError((stage/"run.log").read_text()[-3000:])
    assert (stage/"blocked").read_text().splitlines()==denied
    read=lambda p:json.loads(p.read_bytes())
    out=stage/"out";doc=read(out/"report.json")
    assert doc["iq_sha256"]==IQ and doc["consumed_sample_pairs"]==3600000 and doc["sample_rate_hz"]==12000
    assert doc["verified_audio_words"]==0 and not doc["verified_audio_files"]
    speech=doc["speech"];item,=speech["files"]
    frozen=read(HERE/"forecasts.json")["replay"]
    assert speech["profile"]=="pitch_synchronous_bundled_speech" and speech["projection_sha256"]==frozen["direct"]
    assert item["received_ranges"]==[[0,14840]] and item["harmonic_words"]==3150
    original=out/"radio/estimated-speech/estimate-001.wav"
    assert sha(original)==item["bundled_sha256"]==frozen["original"]
    delivered=out/item["file"]
    assert sha(delivered)==item["sha256"]==frozen["signed"]
    music,=doc["music"]["files"]; assert sha(out/music["file"])==music["sha256"]
    with sf.SoundFile(delivered) as handle:
        assert handle.samplerate==32000 and len(handle)==9497600
        for a,b in ((57,76),(95,114)):
            handle.seek(a*32000); cut=handle.read((b-a)*32000,dtype="int16")
            published,sr=sf.read(HERE/f"nov28-{a}-{b}-bundled-harmonic.flac",dtype="int16")
            assert sr==32000 and np.array_equal(cut,published)
    assert sha(PUBLIC)==manifest_hash
    return dict(verifier=sha(Path(__file__)),command=args,input=IQ,only_staged_signals=signals,sample_pairs=3600000,
        original_checkout_denied=True,graph_packages_denied=denied,runtime_graph_import_attempts=0,
        manifest_key_count=len(actual),published_manifest_sha256=manifest_hash,
        staged_files_sha256=sha256(json.dumps(actual,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        staged_differences={k:v for k,v in actual.items() if files[k]!=v},dream=sha(binary),private_libraries=private,
        entrypoints=(stage/"entries").read_text().splitlines(),projection=speech["projection_sha256"],original=sha(original),
        signed=sha(delivered),music=music["sha256"],timeline_samples=9497600,received_words=14840,
        harmonic_words=3150,whole_file_gain=item["gain"],matched_signed_excerpt_seconds=[[57,76],[95,114]],verified_complete_evs_words=0)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("iq",type=Path);p.add_argument("dream",type=Path);p.add_argument("receipt",type=Path)
    args=p.parse_args()
    with TemporaryDirectory(prefix="kcbs-bundled-pitch-") as d:r=verify(Path(d),args.iq.resolve(),args.dream.resolve())
    args.receipt.write_text(json.dumps(r,indent=2)+"\n")
