"""Freeze independently derived Hangul category posterior series on the registered intervals."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import logsumexp, softmax
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import recognize as ctc

SEAL = "ae9231724e08a94bfd0365613eadd5be4e71e3af3c1b227d70661edf375d7298"
FAMILIES = ("onset", "vowel", "coda")
SIZES = (19, 21, 28)


def series(session, vocabulary, waveform, rate):
    """Same model input grid as recognize.py; keep class marginals before CTC collapse."""
    sound = ctc.prepared(waveform, rate)
    count = 1 + (len(sound) - ctc.RECEPTIVE) // ctc.HOP
    letters = sorted((i, ord(s) - 0xac00) for s, i in vocabulary.items()
                     if len(s) == 1 and 0xac00 <= ord(s) <= 0xd7a3)
    ids, offsets = np.array(letters).T
    classes = (offsets // 588, offsets // 28 % 21, offsets % 28)
    mapping = np.concatenate([np.eye(n)[idx] for n, idx in zip(SIZES, classes)], axis=1)
    observations, log_odds, greedy = [], [], []
    for a in range(0, count, 600):
        b = min(a + 600, count)
        lo, hi = max(0, a - 100), min(count, b + 100)
        end = (hi - 1) * ctc.HOP + ctc.RECEPTIVE if hi < count else len(sound)
        x = sound[lo * ctc.HOP:end]
        x = (x - x.mean()) / np.sqrt(x.var() + 1e-7)
        logits, = session.run(["logits"], {"input_values": x[None]})
        if logits.shape != (1, hi-lo, len(vocabulary)) or not np.isfinite(logits).all():
            raise ValueError("unexpected CTC frame grid")
        owned = logits[0, a-lo:b-lo].astype(np.float64)
        selected = owned[:, ids]
        other = np.ones(owned.shape[1], dtype=bool)
        other[ids] = False
        log_odds.append(np.clip(logsumexp(selected, axis=1) - logsumexp(owned[:, other], axis=1), -12, 12))
        observations.append(softmax(selected, axis=1) @ mapping)
        greedy.append(owned.argmax(axis=1).astype("<i2"))
    n = count // 5
    frames = np.concatenate(observations)[:5*n].reshape(n, 5, -1).mean(axis=1)
    for family in np.split(frames, (19, 40), axis=1):
        if not np.allclose(family.sum(axis=1), 1):
            raise ValueError("non-unit Hangul class marginal")
    audio = sound[:n*1600].reshape(n, 1600).astype(float)
    rms = np.log(np.maximum(np.sqrt(np.mean(audio**2, axis=1)), 1e-12))
    activity = np.concatenate(log_odds)[:5*n].reshape(n, 5).mean(axis=1)
    return np.column_stack((rms, activity, frames)), ctc.sha256(np.concatenate(greedy).tobytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new scratch directory")
    args = parser.parse_args()
    ctc.checked(HERE / "protocol.md", SEAL)
    vocabulary = ctc.read(ctc.checked(ctc.WORK / "vocab.json", ctc.VOCAB))
    opts = ctc.ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    session = ctc.ort.InferenceSession(str(ctc.checked(ctc.WORK / "model.onnx", ctc.MODEL)), opts,
                                       providers=["CPUExecutionProvider"])
    args.out.mkdir(parents=True, exist_ok=False)
    arrays, sources = {}, {}
    def add(name, wave, rate, pin, **source):
        arr, greedy = series(session, vocabulary, wave, rate)
        arrays[name] = arr
        sources[name] = dict(wav_sha256=pin, sample_rate=rate, samples=len(wave),
                             bins=len(arr), greedy_sha256=greedy, **source)

    for cohort, folder in ctc.FOLDERS.items():
        seal = ctc.read(folder / "frozen.json")
        chosen = [(i, u) for i,u in enumerate(seal["utterances"])
                  if u["end_sample"] - u["start_sample"] >= 5 * 32000][:4]
        if len(chosen) != 4:
            raise ValueError("requires four eligible source files")
        for arm in ("clean", "stock", "waveform"):
            rec = seal["files"][arm]
            audio, rate = sf.read(ctc.checked(folder / rec["path"], rec["sha256"]))
            if rate != 32000 or audio.ndim != 1:
                raise ValueError("unexpected authoring clock")
            for j, (i, u) in enumerate(chosen):
                a = u["start_sample"]
                add(f"{cohort}-{j}-{arm}", audio[a:a+5*rate], rate, rec["sha256"],
                    enrollment_index=i, filename=u["filename"], start_sample=a)
        print("finished", cohort, flush=True)

    meta = ctc.read(ctc.ROOT / "examples/receiver-control/estimated-speech/waveform-scores.json")
    tokens = ctc.read(ctc.WORK / "tokens.json")
    for kind, path, pin in (("drm", "receiver-waveform/estimated-speech/estimate-001.wav", meta["wav_sha256"]),
                            ("am", "comparison/6100.wav", meta["am_sha256"])):
        audio, rate = sf.read(ctc.checked(ctc.FIELD / "simulcast-validation" / path, pin))
        for a, duration in [(6,6), (57,19), (95,19), (57,6), (95,6)]:
            if duration == 6 and a != 6 and kind == "drm":
                continue
            onset = a if kind == "drm" else a - 5.26 - 326/12800
            n = rate * duration
            if kind == "drm":
                cut = audio[a*rate:a*rate+n]
            else:
                cut = np.interp(onset*rate + np.arange(n), np.arange(len(audio)), audio)
            name = f"{kind}-{a}-{duration}"
            add(name, cut, rate, pin, start_seconds=onset)
            if duration == 19 and sources[name]["greedy_sha256"] != tokens["sources"][f"{kind}-{a}"]["labels_sha256"]:
                raise ValueError("radio greedy labels differ from original fixed-window recognition")
        print("finished", kind, flush=True)
    path = args.out / "posteriors.npz"
    np.savez_compressed(path, **arrays)
    ctc.save(args.out / "posterior-seal.json", dict(protocol_sha256=SEAL, model_sha256=ctc.MODEL,
             vocab_sha256=ctc.VOCAB, predictor_sha256=ctc.digest(Path(__file__)),
             arrays_sha256=ctc.digest(path), runtime=ctc.ort.__version__, sources=sources))


if __name__ == "__main__":
    with ctc.threadpool_limits(limits=1):
        main()
