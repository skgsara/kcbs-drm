"""Compare the bounded receiver with sealed stock-study PCM and real RF gap witnesses."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from screen import HERE, ROOT, FIELD, OUT, save
from freeze_station import EST, adjusted, design, rawhash

sys.path.insert(0,str(ROOT/"scripts"))
import kcbs_station_speech as runtime
from estimated_voiced_pitch import export_estimated_voiced_pitch
from evs_lsf_endpoint_bounds import export_endpoint_bounds
from evs_voiced_pitch_bounds import export_voiced_pitch


def make_native(directory,source):
    directory.mkdir()
    (directory/"slots.npz").symlink_to(source)
    export_endpoint_bounds(source,directory/"lsf.npz")
    export_voiced_pitch(source,directory/"bounds.npz")
    export_estimated_voiced_pitch(directory/"bounds.npz",directory/"pitch.npz")
    fields={k:{"file":f} for k,f in (("direct_slots","slots.npz"),("direct_lsf_endpoint_bounds","lsf.npz"),
                                      ("estimated_voiced_pitch","pitch.npz"))}
    save(directory/"report.json",fields)


def verify():
    prior=json.loads((EST/"forecasts.json").read_bytes())["files"]
    expected=json.loads((HERE/"held.json").read_bytes())["files"]
    result={}
    for name in ("kss","fleurs","nov28","nov27-120909","original-6140"):
        with TemporaryDirectory(dir=OUT) as tmp:
            stage=Path(tmp)
            if name in prior:
                ref=prior[name]
                source=ROOT/ref["baseline"]["path"]
                first=ref["first"]
                target=expected[name]["arms"]["received"]["pcm"]
                if name=="nov28":
                    radio=FIELD/"programme-listening/expanded/cf32/radio"
                else:
                    radio=stage/"radio"
                    make_native(radio,ROOT/ref["direct"]["path"])
            else:
                delivery=FIELD/"narrow-runtime"/({"nov27-120909":"new-transfer"}.get(name,name))
                prior_rx=json.loads((delivery/"report.json").read_bytes())
                row,=prior_rx["speech"]["files"]
                source=delivery/row["file"]
                assert runtime.digest(source)==row["sha256"]
                radio=delivery/"radio"
                tr=json.loads((radio/"report.json").read_bytes())["diversity"]
                direct=radio/tr["direct_slots"]["file"]
                assert runtime.digest(direct)==prior_rx["speech"]["projection_sha256"]
                first=20*row["first_native_tick"]+row["first_slot"]
                x,active,pitch,_,base=design(source,direct,first)
                gold,health=adjusted(x,active,pitch,base,"received")
                target=rawhash(gold)
                assert health["rails"]==health["filled_silent_words"]==0
            (stage/"harmonic.wav").symlink_to(source)
            r,base=wavfile.read(source,mmap=True)
            assert r==32000 and len(base)%640==0
            row=dict(file="harmonic.wav",sha256=runtime.digest(source),samples=len(base),
                     first_native_tick=first//20,first_slot=first%20)
            runtime.apply_received(radio,stage,[row])
            path=stage/row["file"]
            sr, y=wavfile.read(path,mmap=True)
            assert sr==32000 and rawhash(y)==target and row["sha256"]==runtime.digest(path)
            silent=~base.reshape(-1,640).any(1)
            assert not y.reshape(-1,640)[silent].any()
            result[name]=dict(pcm=target,wav=row["sha256"],harmonic=row["station_source_sha256"],
                             samples=len(y),silent_words=int(silent.sum()),changed=int((y!=base).sum()),
                             peak=row["maximum_signed_magnitude"],gain=row["station_gain"])
            print(name,result[name],flush=True)
    save(HERE/"runtime.json",dict(model=runtime.MODEL_SHA,receiver=runtime.digest(Path(runtime.__file__)),
         fields=runtime.digest(ROOT/"scripts/kcbs_station_fields.py"),code=runtime.digest(Path(__file__)),sources=result))


if __name__=="__main__":
    verify()
