"""Freeze primary and shorter single-IQ queries before whole-day matching."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"fingerprint"))
from seal import AC, ORIGINAL, MUSIC, OLD, fp, raw, read, save

PROTOCOL = "1a2fcba98af4f276f19f85c28184d4c7c06422e9560b9e6177527e51005a0fa4"
PRIOR = "120fa1ba6164dc6e220a731e8477bbe61e799680ad67c288dc7e9ac7a83bb31f"
OUT = fp.FIELD/"original-nov15-reference/full-day-fingerprint"


def main():
    fp.checked(HERE/"protocol.md",PROTOCOL)
    prior = read(fp.checked(HERE.parent/"fingerprint/queries.json",PRIOR))
    rate, original = wavfile.read(fp.checked(ORIGINAL/"music-001.wav",MUSIC))
    assert rate == 32000 and raw(original)==prior["waveforms"]["music"]["pcm"]
    arrays, sets = {}, {}
    with np.load(fp.checked(HERE.parent/"fingerprint/queries.npz",prior["arrays"])) as old:
        for length in (40,20,30):
            panels = []
            for base in (0,40,80,120):
                start = base + (40-length)//2
                y = original[start*rate:(start+length)*rate]
                codes = fp.fingerprint(samples=y)
                if length==40:
                    np.testing.assert_array_equal(codes,old[f"q{base}"])
                k = f"p{length}_{start}"
                arrays[k] = codes
                received = old["received"][50*start:50*(start+length)]
                panels.append(dict(key=k,start=start,seconds=length,samples=len(y),pcm=raw(y),codes=len(codes),
                                   fingerprint=raw(codes),received_words=int(received.sum()),gap_words=int((~received).sum())))
            sets[str(length)] = panels
    np.savez(HERE/"queries.npz",**arrays)
    save(HERE/"queries.json",dict(protocol=PROTOCOL,prior=PRIOR,iq=prior["iq_sha256"],wav=MUSIC,
             clock=fp.clock(),arrays=fp.digest(HERE/"queries.npz"),code=fp.digest(Path(__file__)),sets=sets))


if __name__=="__main__":
    main()
