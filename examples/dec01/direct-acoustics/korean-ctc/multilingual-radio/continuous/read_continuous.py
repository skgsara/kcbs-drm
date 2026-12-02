"""Seal blind DRM recognition before reading the separate analogue programme."""
import argparse
import json
import shutil
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "strong-model"))
import readback as strong

REG = "f95817db56b9b6c3c8a6664e92dd688654802c5583ec7476871fed73c211a518"
WINDOWS = ((6, 12), (38, 51), (54, 114))
OUT = strong.base.WORK / "continuous"
raw = strong.base
DRM = raw.FIELD / "programme-listening/cf32/speech-001.wav"
AM = raw.FIELD / "simulcast-validation/sideband-reference/reference.npy"


def cached_six_seconds(label, path, folder):
    """Reuse a previous six-second run only with the exact same WAV, model and settings."""
    if label not in {"drm-6", "drm-6-reverse", "am-6"}:
        return False
    previous = strong.read(raw.checked(strong.OUT/"hypotheses.json",
        "f36b1bf696056afac0d990b5193f32aadb5a5862600c7400b0f789c649a2d7e8"))
    source = strong.read(raw.checked(strong.OUT/"inputs.json", previous["inputs_sha256"]))
    if previous["model_sha256"]!=strong.MODEL or raw.digest(path)!=source["files"][label]["wav_sha256"]:
        raise ValueError("Earlier six-second experiment used a different model or waveform")
    for lang, rec in previous["files"][label].items():
        name = label+"-"+lang
        done = folder/(name+".done")
        if done.exists():
            continue
        shutil.copyfile(raw.checked(strong.OUT/rec["file"],rec["sha256"]),folder/(name+".json"))
        shutil.copyfile(raw.checked(strong.OUT/(name+".log"),rec["log_sha256"]),folder/(name+".log"))
        done.write_text(rec["sha256"]+"\n")
    return True


def transcribe(label, signal, folder, model, exe):
    y = resample_poly(signal, 1, 2)
    gain = min(.1 / np.sqrt(np.mean(y*y)), .95 / np.max(np.abs(y)))
    path = folder / (label + ".wav")
    wavfile.write(path, 16000, np.rint(32768 * gain * y).astype("<i2"))
    cached = cached_six_seconds(label,path,folder)
    rows = {}
    for lang in ("ko", "auto"):
        prefix = folder / (label + "-" + lang)
        js = prefix.with_suffix(".json")
        done = prefix.with_suffix(".done")
        if not done.exists():
            args = [str(exe), "-m", str(model), "-t", "2", "-ng", "-bo", "1", "-bs", "1",
                    "-mc", "0", "-nf", "-l", lang, "-ojf", "-of", str(prefix), "-f", str(path)]
            with prefix.with_suffix(".log").open("wb") as log:
                subprocess.run(args, check=True, stdout=log, stderr=subprocess.STDOUT)
            done.write_text(raw.digest(js) + "\n")
        raw.checked(js, done.read_text().strip())
        data = json.loads(js.read_bytes().decode("utf8", "surrogateescape"), strict=False)
        if data["params"]["language"] != lang or data["params"]["translate"]:
            raise ValueError("Unregistered recognizer setting")
        rows[lang] = dict(sha256=raw.digest(js), file=js.name, language=data["result"]["language"],
                          log_sha256=raw.digest(prefix.with_suffix(".log")))
    return dict(wav_sha256=raw.digest(path), seconds=len(y)/16000, eligible_six_second_cache=cached, trials=rows)


def run(which):
    folder = OUT / which
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "hypotheses.json").exists():
        raise FileExistsError(folder / "hypotheses.json")
    raw.checked(HERE / "protocol.md", REG)
    model = raw.checked(strong.WORK / "ggml-large-v3-turbo-q5_0.bin", strong.MODEL)
    raw.checked(strong.WORK / "whisper.cpp-v1.7.6.tar.gz", strong.TAR)
    exe = strong.WORK / "build/bin/whisper-cli"
    if which == "drm":
        pcm = strong.waveform(DRM, strong.SOURCE)
        if len(pcm) != 9497600:
            raise ValueError("Wrong single-IQ timeline")
        prior = None
    else:
        sealed = OUT / "drm/hypotheses.json"
        prior = raw.digest(sealed)
        registration = strong.read(sealed)
        if registration["protocol"] != REG or len(registration["files"]) != 6:
            raise ValueError("DRM hypotheses are incomplete")
        for row in registration["files"].values():
            for trial in row["trials"].values():
                raw.checked(sealed.parent / trial["file"], trial["sha256"])
        pcm = np.load(raw.checked(AM, raw.AM), allow_pickle=False)
    rows = {}
    for a, b in WINDOWS:
        label = f"{which}-{a}"
        if which == "drm":
            signal = pcm[32000*a:32000*b]
            rows[label + "-reverse"] = transcribe(label+"-reverse", signal[::-1], folder, model, exe)
        else:
            loc = a*12000 - 63120 - 326*15/16 + np.arange((b-a)*32000)*3/8
            lo, hi = int(np.floor(loc[0])), int(np.ceil(loc[-1]))+1
            signal = np.interp(loc, np.arange(lo,hi), pcm[lo:hi])
        rows[label] = transcribe(label, signal, folder, model, exe)
    strong.save(folder/"hypotheses.json", dict(protocol=REG, code=raw.digest(Path(__file__)), model=strong.MODEL,
                recognizer_binary=raw.digest(exe), input_sha256=strong.SOURCE if which=="drm" else raw.AM,
                sealed_drm_hypotheses=prior, files=rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("signal",choices=["drm","am"])
    run(parser.parse_args().signal)
