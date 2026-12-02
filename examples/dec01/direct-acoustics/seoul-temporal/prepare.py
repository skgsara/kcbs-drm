"""Verify the existing Seoul recordings and cache only projected features and stock acoustic labels."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
SEOUL_STUDY = HERE.parent / "seoul-spectrum"
GENERAL = HERE.parent / "speech-generalization"
sys.path.insert(0, str(GENERAL))
from physical_features import physical_features
from prepare_korean import direct_words, prior, VISIBLE

OCTETS = (0, 2, 3, 5, 6, 8)
DIGEST = prior.envelope.sha256


def arrays(words, pcm):
    if words.dtype != np.uint8 or words.shape != (len(pcm)//640,33) or len(pcm)!=640*len(words):
        raise ValueError("word/PCM length mismatch")
    if np.any(words[:,~VISIBLE]):
        raise ValueError("received projection contains values outside the universal mask")
    features, labels = [], []
    for start in range(0,len(words),1024):
        end = min(start+1024,len(words))
        block = words[start:end]
        features.append(physical_features(block,np.broadcast_to(VISIBLE,block.shape)))
        # The centered 40 ms FFT uses PCM from both sides of each 20 ms frame.
        a,b = max(0,start-1), min(len(words),end+1)
        labels.append(prior.spectral_labels(pcm[a*640:b*640])[start-a:end-a])
    return np.concatenate(features), words[:,OCTETS].copy(), np.concatenate(labels)


def prepare(source, cache):
    cache.mkdir(exist_ok=True,parents=True)
    pinned = json.loads((SEOUL_STUDY / "receipt.json").read_text())["speakers"]
    binary = prior.ROOT / "work/evs_gcc_independent/EVS_dec"
    results = []
    for ref in pinned:
        name = ref["speaker"]
        home = source / name
        bitstream = home / "speech.192"
        if DIGEST(bitstream)!=ref["stream_sha256"] or DIGEST(home/"input.pcm")!=ref["input_sha256"]:
            raise ValueError(f"Seoul source {name} changed")
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)/"stock.pcm"
            subprocess.run([binary,"-q","32",bitstream,raw],check=True,capture_output=True)
            if DIGEST(raw)!=ref["decoded_pcm_sha256"]:
                raise ValueError(f"Seoul stock PCM {name} changed")
            x,octets,y = arrays(direct_words(bitstream),np.fromfile(raw,"<i2"))
        if len(x)!=ref["frames"] or len(x)!=12000:
            raise ValueError("incorrect source duration")
        file=cache/(name+".npz")
        np.savez_compressed(file, continuous=x, octets=octets, bands=y)
        results.append(dict(speaker=name, frames=len(x), source_sha256=ref["source_sha256"],
                            stream_sha256=ref["stream_sha256"], stock_pcm_sha256=ref["decoded_pcm_sha256"],
                            file=file.name, sha256=DIGEST(file)))
        print(f"{name} {len(x)} frames",flush=True)
    files=[Path(__file__),GENERAL/"physical_features.py",GENERAL/"prepare_korean.py",prior.HERE/"score.py",
           SEOUL_STUDY/"receipt.json",binary]
    files.extend(prior.ROOT/"scripts"/f for f in ("evs_direct_acoustics.py","evs_direct_gains.py","evs_direct_pulses.py",
                                                  "evs_direct_subframe_pitch.py","evs_direct_tbe.py","received_acoustic_fields.py"))
    manifest=dict(recordings=results, hashes={str(f.relative_to(prior.ROOT)):DIGEST(f) for f in files})
    (cache/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    work=prior.ROOT/"work/dec01-iq"
    p.add_argument("--source",type=Path,default=work/"seoul-speech/prepared")
    p.add_argument("--cache",type=Path,default=work/"seoul-temporal/features")
    args=p.parse_args()
    prepare(args.source,args.cache)
