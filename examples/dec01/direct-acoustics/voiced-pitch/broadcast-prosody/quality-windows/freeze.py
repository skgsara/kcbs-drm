"""Seal all November 28 two-second native windows and verify receive-clock coverage."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forecast import AC, FIELD, PANELS, ROOT, WORK, checked, read, save, sha
sys.path.insert(0,str(ROOT/"scripts"))
from estimate_kcbs_speech import observed

REG="f0b303ecdbbd77f8bf9e812fe4debdf1a8db2fdd698008975a238428c756fe35"
FOLDER=FIELD/"programme-listening/expanded/cf32"
SPEECH=WORK/"nov28-selected-received.wav"
SPEECH_SHA="9928f7ddeb824bd30dcadb365d08e86fbc81e35e4b6e748b8ca570e88788467a"


def main():
    checked(HERE/"protocol.md",REG)
    clean=read(HERE.parent/"clean-speech.json")
    sealed=read(HERE.parent/"mix-seal.json")["files"]["nov28"]
    report=read(FOLDER/"report.json")
    assert clean["iq"]==report["iq_sha256"] and clean["only_signal"]==["input.cf32"]
    assert clean["files"]["listening/speech-001.wav"]==sealed["arms"]["received"]["sha256"]==SPEECH_SHA
    fs,data=wavfile.read(checked(SPEECH,SPEECH_SHA))
    n=sealed["timeline_words"]
    assert fs==32000 and data.dtype==np.int16 and data.shape==(n*640,)
    item,=report["speech"]["files"]
    origin=item["first_native_tick"]*20+item["first_slot"]
    assert sealed["first_word"]==origin and item["samples"]==len(data)
    mask=np.zeros(n,bool)
    for lo,count in item["received_ranges"]:
        mask[lo:lo+count]=True
    pin=report["speech"]["projection_sha256"]
    assert pin==clean["native_projection"]
    coords,_=observed(checked(FOLDER/"radio/transport/direct-slots.npz",pin))
    np.testing.assert_array_equal(np.flatnonzero(mask)+origin,coords)
    assert mask.sum()==clean["estimated_words"] and not data.reshape(-1,640)[~mask].any()
    panels=sorted(PANELS)
    rows=[]
    for a,b in panels:
        for t in range(a,b-1,2):
            y=data[t*fs:(t+2)*fs]
            received=mask[50*t:50*(t+2)]
            rows.append(dict(parent=[a,b],start=t,end=t+2,native_word=origin+50*t,
                     received=int(received.sum()),signed_pcm_sha256=sha256(y.tobytes()).hexdigest()))
    assert len(rows)==37
    save(HERE/"query.json",dict(protocol=REG,iq=clean["iq"],verified_evs_words=clean["verified_complete_evs_words"],
         speech=SPEECH_SHA,projection=pin,estimated_words=int(mask.sum()),native_origin=origin,whole_timeline_words=n,
         report=sha(FOLDER/"report.json"),clean_receipt=sha(HERE.parent/"clean-speech.json"),code=sha(Path(__file__)),
         windows=rows,omitted_tail_seconds=sum((b-a)%2 for a,b in panels)))


if __name__=="__main__":
    main()
