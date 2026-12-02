"""Screen archived original speech and anonymously check for train/test voice overlap before fitting."""
from hashlib import file_digest
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

import numpy as np
import onnxruntime as ort
from scipy.signal import resample_poly
from vosk import KaldiRecognizer, Model, SetLogLevel

from fetch import HERE, SOURCES, WORK

RESOURCES = {
    "silero": ("https://raw.githubusercontent.com/snakers4/silero-vad/6478567951ae5c9979ad7b234185b5515f4be7a1/src/silero_vad/data/silero_vad.onnx",
               "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"),
    "speaker": ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx",
                "e9848563da86f263117134dfd7ad63c92355b37de492b55e325400c9d9c39012"),
}
DONORS = ("flats", "factory", "facilities")
PRIMARY = ("address", "weather")


def session(name):
    p = WORK / "models" / (name + ".onnx")
    url, pin = RESOURCES[name]
    if not p.is_file():
        p.parent.mkdir(exist_ok=True, parents=True)
        with urlopen(Request(url, headers={"User-Agent": "kcbs-drm-audio-research/1"}), timeout=90) as stream:
            data = stream.read()
        p.write_bytes(data)
    with p.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != pin:
            raise ValueError("Analysis model changed")
    so = ort.SessionOptions()
    so.intra_op_num_threads = so.inter_op_num_threads = 1
    return ort.InferenceSession(str(p), so, providers=["CPUExecutionProvider"])


def speech_fraction(pcm, vad):
    audio = pcm.astype("f4") / 32768
    padded = np.pad(audio, (64, 0))
    state = np.zeros((2, 1, 128), "f4")
    decisions = []
    for first in range(0, len(audio), 512):
        x = padded[first:first + 576][None]
        score, state = vad.run(None, {"input": x, "state": state, "sr": np.asarray(16000, dtype=np.int64)})
        decisions.append(float(score.item()) >= .5)
    return np.mean(np.reshape(decisions, (12, 250)), axis=1)


def accepted_tokens(pcm, model):
    rec = KaldiRecognizer(model, 16000)
    rec.SetWords(True)
    words = []
    for i in range(0, len(pcm), 4000):
        if rec.AcceptWaveform(pcm[i:i + 4000].tobytes()):
            words += json.loads(rec.Result()).get("result", [])
    words += json.loads(rec.FinalResult()).get("result", [])
    bins = np.zeros(12, np.int32)
    for w in words:
        if w["conf"] >= .65 and re.search("[가-힣]", w["word"]):
            bins[min(11, int((w["start"] + w["end"]) / 16))] += 1
    return bins


def speaker_embedding(pcm, model):
    frames = np.lib.stride_tricks.sliding_window_view(pcm.astype(float), 400)[::160].copy()
    frames -= frames.mean(axis=1, keepdims=True)
    frames[:, 1:] -= .97 * frames[:, :-1]
    frames[:, 0] *= .03
    power = np.abs(np.fft.rfft(frames * np.hamming(400), n=512)) ** 2
    hz = np.fft.rfftfreq(512, 1/16000)
    mel = 1127 * np.log1p(hz / 700)
    edges = np.linspace(1127 * np.log1p(20/700), mel[-1], 82)
    bands = np.maximum(0, np.minimum((mel[None] - edges[:-2, None]) / np.diff(edges)[:-1, None],
                                      (edges[2:, None] - mel[None]) / np.diff(edges)[1:, None]))
    feats = np.log(np.maximum(power @ bands.T, np.finfo("f4").eps))
    feats -= feats.mean(axis=0)
    embedding, = model.run(None, {"feats": feats[None].astype("f4")})
    vec = embedding.ravel().astype(float)
    return vec / max(np.linalg.norm(vec), 1e-12)


def screen():
    vad, speaker = session("silero"), session("speaker")
    SetLogLevel(-1)
    recog = Model(str(WORK.parent / "open-speech/vosk-model-small-ko-0.22"))
    rows, vectors = {}, {}
    for name in SOURCES:
        pcm32 = np.fromfile(WORK / "prepared" / name / "input.pcm", "<i2")
        pcm = np.clip(np.rint(resample_poly(pcm32.astype(float), 1, 2)), -32768, 32767).astype("<i2")
        fractions = speech_fraction(pcm, vad)
        tokens = accepted_tokens(pcm, recog)
        rows[name] = []
        for i, (fraction, n) in enumerate(zip(fractions, tokens)):
            accepted = bool(fraction >= .6 and n >= 3)
            if accepted:
                vectors[name, i] = speaker_embedding(pcm[i * 128000:(i + 1) * 128000], speaker)
            rows[name].append(dict(block=i, speech_fraction=float(fraction), high_confidence_korean_tokens=int(n),
                                   speech_eligible=accepted))
        print(name, sum(x["speech_eligible"] for x in rows[name]), flush=True)
    use = [n for n in DONORS if sum(x["speech_eligible"] for x in rows[n]) >= 2]
    donor = [value for (n, _), value in vectors.items() if n in use]
    if len(use) < 2:
        raise ValueError("Fewer than two eligible donor programmes")
    for name, rr in rows.items():
        for row in rr:
            eligible = row["speech_eligible"]
            if eligible and name in PRIMARY:
                v = vectors[name, row["block"]]
                row["maximum_training_cosine"] = max(float(v @ d) for d in donor)
                eligible = row["maximum_training_cosine"] < .4
            row["admitted"] = eligible and (name not in DONORS or name in use)
    between = [float(a @ b) for (n, _), a in vectors.items() for (m, _), b in vectors.items()
               if (n, m) == PRIMARY]
    result = dict(models_sha256={n: v[1] for n, v in RESOURCES.items()}, donor_programmes=use,
                  primary_programme_max_eligible_cosine=max(between, default=None), sources=rows)
    with (WORK / "screen.json").open("x") as out:
        out.write(json.dumps(result, indent=2, allow_nan=False, sort_keys=True) + "\n")


if __name__ == "__main__":
    screen()
