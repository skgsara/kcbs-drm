"""Export the signed IQ-only passage corresponding to the late archive comparison."""
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
original=ROOT/"work/original-iq-listening/3205-speech.wav"
expected=json.loads((HERE/"late-programme/results.json").read_bytes())["source_wav"]
with original.open("rb") as src:
    assert file_digest(src,"sha256").hexdigest()==expected
start=round(169.16*32000)
signal,fs=sf.read(original,start=start,frames=18*32000,dtype="int16")
assert fs==32000 and len(signal)==576000
dest=HERE/"3205-iq-programme-18s.flac"
sf.write(dest,signal,fs,format="FLAC",subtype="PCM_16")
out,rate=sf.read(dest,dtype="int16")
assert rate==fs and np.array_equal(signal,out)
print(sha256(signal.tobytes()).hexdigest())
