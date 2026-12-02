"""Run each IQ-derived forecast independently; write a separate seal before scoring."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_limits

from carrier import ROOT, HERE, Engine, causal, estimate, shipped

BASE = ROOT / "work/dec02-spectrum"
WORK = BASE / "coordinate-stable-speech"
PROTO = "3bdb92eb317770748c9f629d042fda09eeafde7d2550bb36a8c57f960c4bac6b"
NAMES = ("member","peer","nov28","kss","s05","s10","s15","s20","s25","s30","s35","s40")
PINS = {"member":"bda3f500aaab2032de0e93c493e87650767be1504b29085679cf7082e4b5b952",
        "peer":"e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df",
        "nov28":"31cbb43ae9d6e196d32fb1a2ead8f5a82d8fbec1e0480540eba31b1133ffd6ff"}


def digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def checked(path, checksum):
    if digest(path) != checksum:
        raise ValueError(f"Wrong SHA256 at {path}")
    return path


def save(path, obj):
    with path.open("x") as handle:
        handle.write(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def source(name):
    if name in PINS:
        directory = {"member":"nov28-3205-long/receiver","peer":"edogawa-6140/receiver",
                     "nov28":"simulcast-validation/receiver-waveform"}[name]
        folder = BASE / directory
        info = read(folder/"report.json")
        iq = checked(Path(info["source"]), PINS[name])
        data = info.get("diversity", {}).get("direct_slots") or info["direct_slots"]
        path = folder/data["file"]
        if set(s["service_id"] for s in info["services"]) != {"A00002"} or info["sample_pairs"] != info["consumed_sample_pairs"]:
            raise ValueError("Different identity or sample extent")
        coords, words = shipped.observed(path)
    elif name == "kss":
        folder = BASE / "kss-readback-labelled"
        pin = read(checked(folder/"frozen.json", "288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d"))
        iq = checked(folder/"challenge.wav", pin["iq_sha256"])
        path = checked(folder/"programme-slots.npz", pin["projection_sha256"])
        coords, words = shipped.observed(path)
    else:
        roster = read(HERE.parent/"waveform-speech-objective/level-calibration/fresh-eight.json")
        info = next(r["receiver"] for r in roster["sources"] if r["source"] == name)
        folder = BASE/"speaker-diversity/holdouts"/name
        iq = checked(folder/"challenge.wav", info["iq_sha256"])
        path = checked(folder/"rx/native/direct-slots.npz", info["direct_projection_sha256"])
        coords, words = shipped.observed(path)
        start, stop = info["native_tick_half_open"]
        ok = (coords >= 20*start) & (coords < 20*stop)
        coords, words = coords[ok], words[ok]
        if not np.array_equal(coords,np.arange(90000000,90003000)):
            raise ValueError("Incorrect Seoul clock")
    return words, coords, {"iq":str(iq.relative_to(ROOT)), "iq_sha256":digest(iq),
                           "projection":str(path.relative_to(ROOT)), "projection_sha256":digest(path)}


def forecast(name):
    checked(HERE/"protocol.md", PROTO)
    engine = Engine()
    words, coords, info = source(name)
    a, b = (2634489000, 2634498500) if name in ("member","peer") else (int(coords[0]),int(coords[-1])+1)
    selected = (coords >= a) & (coords < b)
    dest = WORK/name
    dest.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        kernel = causal.native_render(Path(tmp))
        with patch.object(causal, "native_render", lambda directory: kernel):
            stable, _ = estimate(words, coords, engine, True, a, b)
            arrays = dict(stable=stable, coords=coords[selected])
            if name in ("member", "peer"):
                phase_only, original = estimate(words, coords, engine, False, a, b, baseline=True)
                arrays.update(phase_only=phase_only, original=original)
    path = dest/"forecast.npz"
    with path.open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    save(dest/"receipt.json", dict(**info, words=len(words), saved_words=int(selected.sum()),
                                   base_sha256=shipped.MODEL_SHA, waveform_sha256=engine.pin,
                                   code_sha256={f:digest(HERE/f) for f in ("freeze.py","carrier.py")},
                                   direct_words_saved_sha256=sha256(words[selected].tobytes()).hexdigest(),
                                   protocol_sha256=PROTO, forecast_sha256=digest(path)))
    print(name, "sealed", len(stable), flush=True)


def seal():
    receipts = {n:read(WORK/n/"receipt.json") for n in NAMES}
    for name,r in receipts.items():
        checked(WORK/name/"forecast.npz",r["forecast_sha256"])
        if r["protocol_sha256"]!=PROTO or any(digest(HERE/k)!=v for k,v in r["code_sha256"].items()):
            raise ValueError("Inconsistent forecast inputs")
    save(WORK/"seal.json",dict(protocol_sha256=PROTO, sources=receipts))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("names", nargs="+", choices=(*NAMES,"seal"))
    args=p.parse_args()
    with threadpool_limits(limits=1):
        for name in args.names:
            if name=="seal":
                seal()
            else:
                forecast(name)
