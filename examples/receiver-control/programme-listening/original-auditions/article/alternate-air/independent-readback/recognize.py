"""Read a single source in isolation and keep the original-IQ hypothesis sealed."""
import argparse
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import subprocess

import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").exists())
FIELD = ROOT/"work/dec02-spectrum"
BUNDLES = FIELD/"multilingual-radio"
STORE = FIELD/"article-independent-whisper"
IQ = ROOT/"work/original-iq-listening/3205-speech.wav"
IQ_DIGEST = "b50b404a0a87280b1ffc1a42d87d27b57f19a13a20051c681eef0582a20b6cd9"
SHARED = ROOT/"examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/readback.py"
spec = spec_from_file_location("published_whisper_timing", SHARED)
shared = module_from_spec(spec)
spec.loader.exec_module(shared)
MODELS = {"base": (BUNDLES/"model/ggml-base.bin",shared.MODEL),
          "large": (BUNDLES/"strong-model/ggml-large-v3-turbo-q5_0.bin",
                    "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2")}
EXE = BUNDLES/"strong-model/build/bin/whisper-cli"


def sha(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def save(path,data):
    temp=path.with_suffix(".pending")
    temp.write_text(json.dumps(data,indent=2,ensure_ascii=True,allow_nan=False)+"\n")
    temp.replace(path)


def render(label, values, rate):
    from math import gcd
    div=gcd(rate,16000)
    y=resample_poly(values.astype(float),16000//div,rate//div)
    gain=min(.1/np.sqrt(np.mean(y*y)),.95/np.max(abs(y)))
    path=STORE/(label+".wav")
    wavfile.write(path,16000,np.rint(32768*gain*y).astype("<i2"))
    return path


def records(prefix, lang):
    jf=prefix.with_suffix(".json")
    log=prefix.with_suffix(".log")
    js=json.loads(jf.read_bytes().decode("utf8","surrogateescape"),strict=False)
    assert not js["params"]["translate"] and js["params"]["language"]==lang
    tag=re.search(r"auto-detected language: (\S+) \(p = ([0-9.]+)\)",log.read_text(errors="replace"))
    if lang=="auto":
        assert tag and tag.group(1)==js["result"]["language"]
    return dict(language=js["result"]["language"],auto_probability=None if tag is None else float(tag.group(2)),
        timed_words=shared.timed_words(js),
        segments=[dict(text=v["text"].encode("utf8","surrogateescape").decode("utf8","replace"),milliseconds=v["offsets"]) for v in js["transcription"]],
        output_sha256=sha(jf),log_sha256=sha(log))


def read(label, path, model, langs=("auto","ko")):
    weight,pin=MODELS[model]
    assert sha(weight)==pin
    result={}
    for lang in langs:
        pref=STORE/(label+"-"+model+"-"+lang)
        done=pref.with_suffix(".done")
        if not done.exists():
            argv=[str(EXE),"-m",str(weight),"-t","2","-ng","-bo","1","-bs","1","-mc","0","-nf","-l",lang,"-ojf","-of",str(pref),"-f",str(path)]
            with pref.with_suffix(".log").open("wb") as log:
                subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,check=True)
            save(done,dict(json=sha(pref.with_suffix(".json")),wav=sha(path),bin=sha(EXE),model=pin))
        stamp=json.loads(done.read_bytes())
        assert stamp==dict(json=sha(pref.with_suffix(".json")),wav=sha(path),bin=sha(EXE),model=pin)
        result[lang]=records(pref,lang)
        print(label,model,lang,"sealed",flush=True)
    return dict(wav_sha256=sha(path),model_sha256=pin,recognizer_sha256=sha(EXE),trials=result)


def prepare_iq(start, reverse=False):
    assert sha(IQ)==IQ_DIGEST
    with sf.SoundFile(IQ) as f:
        assert f.samplerate==32000 and f.channels==1
        f.seek(round(start*f.samplerate))
        x=f.read(18*f.samplerate,dtype="float64")
    assert len(x)==18*32000
    return x[::-1].copy() if reverse else x


def seal_iq():
    path=render("iq",prepare_iq(169.16),32000)
    results={model:read("iq",path,model) for model in MODELS}
    save(HERE/"iq-seal.json",dict(protocol=sha(HERE/"protocol.md"),source_sha256=IQ_DIGEST,source_range=[169.16,187.16],
                                 wav=sha(path),models=results))


if __name__=="__main__":
    STORE.mkdir(exist_ok=True)
    seal_iq()
