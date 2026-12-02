"""Run the normal listener with only the original 6140 IQ and installed fixed assets."""
from collections import Counter
from hashlib import file_digest, sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile
from time import monotonic

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
PUBLIC = ROOT/"examples/receiver-control/programme-listening"
SPEECH = ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody"
GUARD = SPEECH/"envelope-diagnostic/station-adaptation/isolated"
WORK = ROOT/"work/original-iq-listening"


def read(path):
    return json.loads(path.read_bytes())


def file_hash(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def deps(binary, env):
    lines=subprocess.check_output(["ldd",str(binary)],env=env,text=True)
    assert "not found" not in lines
    return {parts[0]:Path(parts[2]) for line in lines.splitlines()
            if len(parts:=line.split())>=3 and parts[1]=="=>"}


def stage_files(stage, source, expected):
    manifest=PUBLIC/"runtime-files.json"
    files=read(manifest)
    for name,pin in files.items():
        path=stage/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,path)
        assert file_hash(path)==pin
    binary=stage/"build/dream-src/dream"
    binary.parent.mkdir(parents=True)
    shutil.copy2(ROOT/"work/dream-clear-control/dream",binary)
    library=stage/"lib"
    library.mkdir()
    guard=stage/"guard"
    guard.mkdir()
    (guard/"sitecustomize.py").write_text((GUARD/"sitecustomize.py").read_text()+"""
class BlockGraph:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'onnx','onnxruntime'}:
            raise ModuleNotFoundError('Acoustic graph unavailable in bundled replay')
sys.meta_path.insert(0,BlockGraph())
""")
    native_guard=library/"guard.so"
    subprocess.run(["cc","-shared","-fPIC","-O2","-o",str(native_guard),str(GUARD/"open_guard.c"),"-ldl"],check=True)
    shutil.copyfile(source,stage/"input.wav")
    assert file_hash(stage/"input.wav")==expected
    env=dict(PATH=os.defpath,LC_ALL="C",HOME=str(stage),PYTHONPATH=str(guard),TMPDIR=str(stage/"tmp"),
             KCBS_STAGE=str(stage),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_GRAPH=str(stage/".absent"),
             KCBS_ENTRIES=str(stage/"entries"),KCBS_OPEN_LOG=str(stage/"opens"),PYTHONDONTWRITEBYTECODE="1",
             PYTHONNOUSERSITE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    (stage/"tmp").mkdir()
    libs={}
    for name,path in deps(binary,env).items():
        if path.resolve().is_relative_to(ROOT):
            shutil.copyfile(path,library/name)
            libs[name]=file_hash(library/name)
    env["LD_LIBRARY_PATH"]=str(library)
    assert all(deps(binary,env)[name]==library/name for name in libs)
    env["LD_PRELOAD"]=str(native_guard)
    inputs=sorted(p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.suffix.lower() in
                  {".wav",".flac",".cf32",".cs8",".mp3",".m4a",".mp4",".pcm",".onnx",".192",".g192"})
    assert inputs==["input.wav"]
    external=[str(source),str(ROOT/"work/original-iq-listening/6140-music.wav"),str(ROOT/"work/dec02-spectrum/simulcast-validation/6100-12k.cf32")]
    probe="""import ctypes,os,sys
c=ctypes.CDLL(None,use_errno=True)
c.fopen.argtypes=[ctypes.c_char_p,ctypes.c_char_p]
c.fopen.restype=ctypes.c_void_p
for p in sys.argv[1:]:
    try: open(p,'rb')
    except PermissionError: pass
    else: raise RuntimeError(p)
    assert not c.fopen(os.fsencode(p),b'rb') and ctypes.get_errno()==13
for n in ('onnx','onnxruntime'):
    try: __import__(n)
    except ModuleNotFoundError as exc: assert 'bundled replay' in str(exc)
    else: raise RuntimeError(n)
"""
    subprocess.run([sys.executable,"-B","-c",probe,*external],cwd=stage,env=env,check=True)
    denied=(stage/"opens").read_text().splitlines()
    assert len(denied)==3 and all(line.startswith("DENY\tcheckout\t") for line in denied)
    (stage/"opens").unlink()
    return env,dict(manifest_sha256=file_hash(manifest),file_count=len(files),initial_signal_files=inputs,
                    preflight_denials=external,dream_sha256=file_hash(binary),libraries=libs)


def export(path, dest, data):
    with NamedTemporaryFile(dir=dest.parent,suffix=".flac") as tmp:
        sf.write(tmp.name,data,32000,subtype="PCM_16")
        check,rate=sf.read(tmp.name,dtype="int16")
        assert rate==32000 and np.array_equal(data,check)
        if not dest.exists():
            os.link(tmp.name,dest)
        assert file_hash(dest)==file_hash(Path(tmp.name))
    return dict(wav_sha256=file_hash(path),lossless_file=str(dest.relative_to(ROOT)),lossless_sha256=file_hash(dest))


def audit(stage, ref):
    sys.path.insert(0,str(ROOT/"examples/receiver-control/fade-recovery"))
    from run import checked_snapshot,stats
    from estimate_kcbs_speech import observed
    folder=stage/"out"
    rx=read(folder/"radio/report.json")
    doc=read(folder/"report.json")
    assert doc["iq_sha256"]==ref["source"] and doc["consumed_sample_pairs"]==6979584 and doc["sample_rate_hz"]==22050
    assert doc["verified_audio_words"]==0 and not doc["verified_audio_files"]
    assert doc["receiver_report_sha256"]==file_hash(folder/"radio/report.json")
    native=folder/"radio/diversity/transport"
    snap=checked_snapshot(native,{})
    coverage=stats(native,snap)
    assert coverage["hashes"]==ref["native"]["hashes"]
    clock=rx["diversity"]["sample_clock_recovery"]
    measured=read(HERE.parents[1]/"guard-harmonics/pilot-native.json")
    assert clock["centered_iq_sha256"]==measured["centered"]
    assert clock["status"]=="combined"
    for arm in clock["arms"]:
        key="measured" if arm["sign"]=="measured" else "opposite"
        prior=measured["arms"][key]
        assert arm["corrected_iq_sha256"]==prior["iq_sha256"] and arm["actual_ratio"]==prior["ratio"]
        for run in arm["passes"]:
            fixed=prior["profiles"][run["profile"]]
            assert run["msc_sha256"]==fixed["msc_sha256"] and run["signalling_sha256"]==fixed["fac_sha256"]
            assert run["transport_status"]=="combined"
            native_manifest=read(folder/"radio"/run["directory"]/"rf/manifest.json")
            assert native_manifest["temporary_source"]["sha256"]==arm["corrected_iq_sha256"]
    coords,words=observed(native/"direct-slots.npz")
    survey_path=ROOT/"examples/dec01/direct-acoustics/korean-readback/mode-survey/survey.py"
    sys.path.insert(0,str(survey_path.parent))
    spec=importlib.util.spec_from_file_location("kcbs_published_mode_survey",survey_path)
    survey=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(survey)
    modes=survey.stock_signalling_table()
    extra=ref["direct"]["extra_words"]
    new_modes=Counter(survey.decode_header(int(word[0]),modes)[1] for word in words[np.isin(coords,extra)])
    assert sum(new_modes.values())==len(extra)
    result={}
    for role in ("speech","music"):
        record,=doc[role]["files"]
        path=folder/record["file"]
        data,rate=sf.read(path,dtype="int16")
        assert rate==32000 and file_hash(path)==record["sha256"] and len(data)==ref["audio"]["samples"]
        origin=20*record["first_native_tick"]+record["first_slot"]
        assert origin==ref["audio"]["origin"]
        available=np.isin(origin+np.arange(len(data)//640),coords)
        assert available.sum()==len(coords) and not data.reshape(-1,640)[~available].any()
        signed=sha256(data.astype("<i2",copy=False)).hexdigest()
        if role=="music":
            assert signed==ref["audio"]["signed_pcm_sha256"]
        result[role]=dict(**export(path,WORK/f"6140-clock-{role}.flac",data),signed_pcm_sha256=signed,
            samples=len(data),peak=int(np.max(np.abs(data.astype(np.int32)))),gap_samples=int((~available).sum())*640)
    return dict(coverage=coverage,status=doc["receiver_status"],verified_complete_evs_words=doc["verified_audio_words"],
                broadcasting_service=doc["services"],input_sha256=doc["iq_sha256"],consumed_pairs=doc["consumed_sample_pairs"],
                source_rate=doc["sample_rate_hz"],new_word_modes=new_modes,audio=result,clock=clock)


if __name__=="__main__":
    source=ROOT/"work/captures/6140you.wav"
    expected="b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b"
    parent=Path(sys.argv[1])
    parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=parent) as temp:
        stage=Path(temp).resolve()
        verifier_hash=file_hash(Path(__file__))
        env,setup=stage_files(stage,source,expected)
        args=["scripts/listen_kcbs_iq.py","input.wav","out","--recover-sample-clock","--bundled-pitch","--station-speech","--stable-music"]
        start=monotonic()
        with (ROOT/"work/dec02-spectrum/narrow-runtime/original-6140-clock-final.log").open("w") as log:
            subprocess.run([sys.executable,"-B",*args],cwd=stage,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
        elapsed=monotonic()-start
        entries=(stage/"entries").read_text().splitlines()
        assert entries.count("listen_kcbs_iq.py")==entries.count("receive_drm_iq.py")==1
        events=(stage/"opens").read_text().splitlines()
        assert not any(line.startswith("DENY") for line in events)
        assert any("kcbs-station-speech" in line for line in events)
        result=audit(stage,read(HERE/"reference.json"))
        result.update(setup=setup,command=args,entrypoints=entries,native_denied_open_attempts=0,
                      elapsed_seconds=elapsed,code=verifier_hash,reference=file_hash(HERE/"reference.json"))
        (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
