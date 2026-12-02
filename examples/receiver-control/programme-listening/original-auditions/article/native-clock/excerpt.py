"""Export the second of two independently matched 12-second local windows."""
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from measure import HERE, ROOT, digest

clock=json.loads((HERE/"results.json").read_bytes())
matched=clock["files"]["receiver"]
start=50
assert matched["adjacent_clip_starts"]==[38]
lag=matched["local_results"][str(start)]["discovery"]["iq_minus_article_words"]
assert lag==matched["global_result"]["discovery"]["iq_minus_article_words"]
wave=ROOT/"work/original-iq-listening/3205-speech.wav"
assert digest(wave)==clock["speech_wav"]
lo=(start*50+lag)*640
x,fs=sf.read(wave,start=lo,frames=12*32000,dtype="int16")
assert fs==32000 and len(x)==384000
path=HERE/"3205-iq-speech-159s.flac"
sf.write(path,x,fs,format="FLAC",subtype="PCM_16")
y,rate=sf.read(path,dtype="int16")
assert rate==fs and np.array_equal(x,y)
