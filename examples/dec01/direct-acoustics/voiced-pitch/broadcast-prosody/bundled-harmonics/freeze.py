"""Apply the production harmonic renderer to pinned, unmodified bundled speech."""
from pathlib import Path
import shutil
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
PROSODY=HERE.parent
sys.path.insert(0,str(PROSODY))
from forecast import AC,FIELD,ROOT,WORK,checked,read,save,sha
from held_mix import known_pitch
from voiced import frequencies_from_words
from kcbs_harmonic_speech import apply_received, synthesize

OUT=WORK/"bundled-harmonics"

def entry(path,**info):
    return dict(path=str(path.relative_to(ROOT)),sha256=sha(path),**info)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    bare=read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    prior=read(PROSODY/"envelope-diagnostic/estimator/studio.json")["sources"]
    cases={}
    for name in ("kss","fleurs","nov28",*prior):
        row=bare[name]
        source=checked(ROOT/row["source"]["path"],row["source"]["sha256"])
        rate,wave=wavfile.read(source,mmap=True); words=len(wave)//640
        assert rate==32000 and wave.dtype==np.int16 and words*640==len(wave)
        if name in prior:
            rec=prior[name]["local_projection"]
            path=checked(ROOT/rec["path"],rec["sha256"])
            _,pitch=frequencies_from_words(path)
            first=prior[name]["first"]
            # Local keys start at zero, but the ordinary RF transport retains the native origin.
            assert np.isfinite(pitch).any()
            pin=rec["sha256"]
            graph=prior[name]["carrier"]
        else:
            first,pitch,pin=known_pitch(name,words)
            graph=read(PROSODY/"envelope-diagnostic/estimator/forecasts.json")["files"][name]["baseline"]
        if len(pitch)!=words:raise ValueError("Native pitch timeline differs from signed waveform")
        served=np.isfinite(pitch)&wave.reshape(-1,640).any(1)
        rotated=pitch.copy()
        rotated[served]=np.roll(rotated[served],served.sum()//2)
        case=dict(baseline=entry(source),current_graph=graph,pitch_source=pin,first=first,words=words,
                  served=int(served.sum()),silent=int((~wave.reshape(-1,640).any(1)).sum()),arms={})
        for label,schedule in (("received",pitch),("rotated",rotated)):
            dest=OUT/f"{name}-{label}.wav"
            health=synthesize(source,dest,schedule,first,OUT/(name+".raw"))
            _,out=wavfile.read(dest,mmap=True)
            assert np.array_equal(out.reshape(-1,640)[~wave.reshape(-1,640).any(1)],wave.reshape(-1,640)[~wave.reshape(-1,640).any(1)])
            case["arms"][label]=entry(dest,**health)
        cases[name]=case
    radio=WORK/"single-iq/listening/radio"
    report=read(radio/"report.json")
    native=read(radio/report["estimated_speech"]["report_file"])
    row,=native["files"]
    assert row["sha256"]==cases["nov28"]["baseline"]["sha256"]
    row.update(samples=row["timeline_slots"]*640)
    stage=OUT/"runtime"
    stage.mkdir(exist_ok=True)
    shutil.copyfile(radio/"estimated-speech"/row["file"],stage/row["file"])
    orig=sha(stage/row["file"])
    apply_received(radio,stage,[row])
    assert orig==sha(stage/"estimate-001.wav") and row["sha256"]==cases["nov28"]["arms"]["received"]["sha256"]
    replay=dict(input_iq=read(WORK/"single-iq/listening/report.json")["iq_sha256"],direct=native["projection_sha256"],
                original=orig,signed=row["sha256"],sample_count=row["samples"],harmonic_words=row["harmonic_words"],
                waveform_profile=native["waveform_profile_sha256"],model=native["model_sha256"])
    save(HERE/"forecasts.json",dict(protocol=sha(HERE/"protocol.md"),code=sha(Path(__file__)),
         engine=sha(ROOT/"scripts/kcbs_harmonic_speech.py"),replay=replay,sources=cases))
if __name__=="__main__":
    main()
