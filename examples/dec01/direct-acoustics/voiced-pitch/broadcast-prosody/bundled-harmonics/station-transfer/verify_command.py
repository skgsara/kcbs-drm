"""Replay bundled pitch, fixed station correction and stable music from the original CF32."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from freeze_transfer import HERE, OUT, STATION, ROOT, checked, digest, load, output, read

ISOLATION=STATION/"isolated"
shared=load("transfer_isolation",ISOLATION/"verify.py")
old=shared.bundled
SENTINEL=".no-graph-staged"
BLOCK=r"""
class BlockGraphImports:
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'onnx','onnxruntime'}:
            with open(os.environ['BLOCKED_MODULES'],'a') as sink:
                sink.write(fullname+'\n')
            raise ModuleNotFoundError('Graph package unavailable in isolated replay')
sys.meta_path.insert(0,BlockGraphImports())
"""
PROBE=r"""
import ctypes,importlib,os
libc=ctypes.CDLL(None,use_errno=True)
libc.fopen.argtypes=[ctypes.c_char_p,ctypes.c_char_p]
libc.fopen.restype=ctypes.c_void_p
libc.fclose.argtypes=[ctypes.c_void_p]
for name in ('ORIGINAL_IQ','AM','ARCHIVE','OTHER_AUDIO','OTHER_GRAPH'):
    p=os.environ[name]
    try: open(p,'rb')
    except PermissionError: pass
    else: raise RuntimeError(name+' permitted by Python')
    assert not libc.fopen(os.fsencode(p),b'rb') and ctypes.get_errno()==13
for name in ('onnx','onnxruntime'):
    try: importlib.import_module(name)
    except ModuleNotFoundError: pass
    else: raise RuntimeError(name+' imported')
with open('input.cf32','rb') as f: assert f.read(1)
fp=libc.fopen(b'input.cf32',b'rb')
assert fp
libc.fclose(fp)
"""


def stage(stage):
    pub=shared.PUBLIC/"runtime-files.json"
    manifest=read(pub,"f836d45ff2e460213d489ab15eb9d511da684f6fabbb62747e9070d08d35c67a")
    for key,pin in manifest.items():
        dest=stage/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        (shutil.copy2 if key.endswith(".py") else old.link)(ROOT/key,dest)
        checked(dest,pin)
    full_size=sum((stage/k).stat().st_size for k in manifest)
    assert len(manifest)==118
    old.link(shared.RAW,stage/"input.cf32")
    checked(stage/"input.cf32",shared.IQ)
    binary=stage/"build/dream-src/dream"
    binary.parent.mkdir(parents=True)
    old.link(ROOT/"work/dream-clear-control/dream",binary)
    pin=read(HERE.parents[1]/"clean-speech.json")
    checked(binary,pin["dream_sha256"])
    libdir=stage/"lib"
    libdir.mkdir()
    guard=stage/"guard"
    guard.mkdir()
    (guard/"sitecustomize.py").write_text((ISOLATION/"sitecustomize.py").read_text()+BLOCK)
    extension=libdir/"guard.so"
    subprocess.run(["cc","-shared","-fPIC","-O2","-o",extension,ISOLATION/"open_guard.c","-ldl"],check=True)
    env=dict(PATH=os.defpath,LC_ALL="C",HOME=str(stage),LD_LIBRARY_PATH=str(libdir),
             KCBS_STAGE=str(stage),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_GRAPH=str(stage/SENTINEL),
             KCBS_OPEN_LOG=str(stage/"file.log"),KCBS_ENTRIES=str(stage/"entries"),
             BLOCKED_MODULES=str(stage/"imports"),PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
             PYTHONPATH=str(guard),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",TMPDIR=str(stage/"tmp"))
    (stage/"tmp").mkdir()
    private={}
    for k,src in old.libs(binary,env).items():
        if src.is_relative_to(ROOT):
            old.link(src,libdir/k)
            private[k]=digest(libdir/k)
    assert private==pin["staged_dream_libraries_sha256"]
    assert all(old.libs(binary,env)[k]==libdir/k for k in private)
    station,=[k for k in manifest if 'station' in k and k.endswith('.npz')]
    weights=stage/station
    with np.load(weights,allow_pickle=False) as published,np.load(STATION/"weights.npz",allow_pickle=False) as fit:
        assert set(published)=={k[5:] for k in fit if k.startswith("base_")}
        for k in published:
            np.testing.assert_array_equal(published[k],fit["base_"+k])
        shapes={k:list(published[k].shape) for k in published}
    env["LD_PRELOAD"]=str(extension)
    return env,dict(manifest_sha256=digest(pub),files=len(manifest),manifest_file_bytes=full_size,
        model_assets_bytes=sum((stage/k).stat().st_size for k in manifest if k.endswith(".npz")),
        dream=digest(binary),private_libraries=private,graph_files=0,station_file=station,station_weights_bytes=weights.stat().st_size,
        station_weights_sha256=digest(weights),all_published_station_arrays_equal_research=True,arrays=shapes,
        guards=dict(python=digest(guard/"sitecustomize.py"),native_source=digest(ISOLATION/"open_guard.c"),native_compiled=digest(extension)))


def preflight(temp,env):
    with TemporaryDirectory() as elsewhere:
        extra=Path(elsewhere)/"external.m4a"
        extra.write_bytes(b"guard test")
        graph=temp/"probe.onnx"
        graph.write_bytes(b"guard test")
        challenge=dict(env,ORIGINAL_IQ=str(shared.RAW),AM=str(shared.FIELD/"simulcast-validation/6100-12k.cf32"),
             ARCHIVE=str(shared.FIELD/"original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a"),
             OTHER_AUDIO=str(extra),OTHER_GRAPH=str(graph))
        subprocess.run([sys.executable,"-B","-c",PROBE],env=challenge,cwd=temp,check=True)
        graph.unlink()
    logs=(temp/"file.log").read_text().splitlines()
    denied=Counter(r.split("\t")[1] for r in logs if r.startswith("DENY\t"))
    assert denied==dict(checkout=3,signal=1,graph=1)
    assert (temp/"imports").read_text().splitlines()==["onnx","onnxruntime"]
    (temp/"file.log").unlink()
    (temp/"imports").unlink()
    suffixes={".cf32",".cs8",".wav",".flac",".m4a",".mp3",".mp4",".192",".g192",".pcm",".aac",".ogg",".onnx"}
    inputs=sorted(str(f.relative_to(temp)) for f in temp.rglob("*") if f.is_file() and f.suffix.lower() in suffixes)
    assert inputs==["input.cf32"]
    return dict(initial_signals=inputs,denied_native_opens=dict(denied),same_python_opens_denied=True,
                unavailable_imports=["onnx","onnxruntime"])


def verify(temp):
    frozen=read(HERE/"forecasts.json")["native_sources"]["nov28"]
    environment,setup=stage(temp)
    probes=preflight(temp,environment)
    args=["scripts/listen_kcbs_iq.py","input.cf32","out","--sample-rate","12000","--bundled-pitch","--station-speech","--stable-music"]
    started=monotonic()
    with (temp/"receiver.log").open("w") as log:
        proc=subprocess.run([sys.executable,"-B",*args],cwd=temp,env=environment,stdout=log,stderr=subprocess.STDOUT)
    elapsed=monotonic()-started
    if proc.returncode:
        raise RuntimeError((temp/"receiver.log").read_text()[-3300:])
    assert not (temp/"imports").exists()
    traces=(temp/"file.log").read_text().splitlines()
    assert not any(t.startswith("DENY\t") or "\tgraph\t" in t for t in traces)
    access=Counter(t.replace(str(temp),"<stage>") for t in traces)
    assert any("\tinput\t" in k for k in access) and any(setup["station_file"] in k for k in access)
    out=temp/"out"
    report=read(out/"report.json")
    assert report["iq_sha256"]==shared.IQ and report["consumed_sample_pairs"]==3600000
    assert report["verified_audio_words"]==0 and not report["verified_audio_files"]
    transport,coords=shared.compared_transport(out)
    assert transport["sha256"]["direct-slots.npz"]==frozen["inputs"]["direct"]["sha256"]
    assert report["speech"]["profile"]=="station_adapted_bundled_pitch_speech"
    fs,=report["speech"]["files"]
    music,=report["music"]["files"]
    signed=checked(out/fs["file"],frozen["signed_wav_sha256"])
    assert fs["sha256"]==digest(signed) and fs["station_source_sha256"]==frozen["inputs"]["baseline"]["sha256"]
    assert fs["station_model_sha256"]==setup["station_weights_sha256"]
    assert fs["station_gain"]==frozen["arms"]["received"]["gain"]
    assert fs["received_ranges"]==[[0,14840]] and fs["harmonic_words"]==3150 and not fs["silence_samples"]
    first=20*fs["first_native_tick"]+fs["first_slot"]
    np.testing.assert_array_equal(coords,np.arange(14840)+first)
    samples,rate=sf.read(signed,dtype="int16")
    assert rate==32000 and len(samples)==9497600
    assert sha256(samples.astype('<i2',copy=False).tobytes()).hexdigest()==frozen["arms"]["received"]["pcm"]
    expected=checked(OUT/"nov28.wav",frozen["signed_wav_sha256"])
    target,_=sf.read(expected,dtype="int16")
    np.testing.assert_array_equal(target,samples)
    clips={}
    for a,b in ((57,76),(95,114)):
        clip=HERE/f"nov28-{a}-{b}.flac"
        x,r=sf.read(clip,dtype="int16")
        assert r==32000 and np.array_equal(x,samples[a*32000:b*32000])
        clips[clip.name]=digest(clip)
    assert digest(out/music["file"])==music["sha256"]
    assert report["music"]["bass_phase_policy"]=="broadband_anchored_quadrature_120ms"
    paired=read(ISOLATION/"results.json")
    assert paired["stage"]["manifest"]==setup["manifest_sha256"]
    assert digest(out/music["file"])==paired["outputs"]["music"]["sha256"]
    checked(shared.PUBLIC/"runtime-files.json",setup["manifest_sha256"])
    return dict(code=digest(Path(__file__)),shared_wire_verifier=digest(ISOLATION/"verify.py"),
        command=args,elapsed_seconds=elapsed,isolated_inputs=probes,release=setup,observed_file_access_counts=dict(access),
        graph_import_attempts=0,entrypoints=(temp/"entries").read_text().splitlines(),forecast=digest(HERE/"forecasts.json"),
        generated_samples=len(samples),signed_wav=digest(signed),signed_pcm=frozen["arms"]["received"]["pcm"],
        matched_signed_samples=int(np.count_nonzero(samples==target)),matched_excerpts=clips,
        station_gain=fs["station_gain"],station_peak=fs["station_peak"],profile=report["speech"]["profile"],
        pitch_source_sha256=fs["station_source_sha256"],music_wav=music["sha256"],graph_sibling_receipt=digest(ISOLATION/"results.json"),
        broadcast_iq_sha256=shared.IQ,complex_sample_pairs=3600000,received_words=len(coords),harmonic_words=3150,
        verified_complete_evs_words=0,transport=transport)


if __name__=="__main__":
    with TemporaryDirectory(prefix="kcbs-station-bundled-") as folder:
        receipt=verify(Path(folder))
    output(HERE/"isolated.json",receipt)
