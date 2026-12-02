"""Check that the clock option reproduces both earlier independent original-3205 WAVs."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"original-6140"))
# This script shares a basename with the 6140 driver, so load it by exact path.
from importlib.util import module_from_spec, spec_from_file_location
spec=spec_from_file_location("isolated_6140_stage",HERE.parent/"original-6140/replay.py")
staging=module_from_spec(spec)
spec.loader.exec_module(staging)
ROOT=staging.ROOT


def run(stage):
    parent=ROOT/"work/dec02-spectrum/narrow-runtime/original-3205/radio"
    previous=staging.PUBLIC/"original-auditions/bundled-stable/3205.json"
    previous_audit=staging.read(previous)
    raw=Path(staging.read(parent/"report.json")["source"])
    env,setup=staging.stage_files(stage,raw,previous_audit["iq"])
    args=["scripts/listen_kcbs_iq.py","input.wav","out","--recover-sample-clock","--bundled-pitch","--stable-music"]
    started=monotonic()
    log=ROOT/"work/dec02-spectrum/narrow-runtime/original-3205-clock-listener.log"
    with log.open("w") as f:
        subprocess.run([sys.executable,"-B",*args],cwd=stage,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    elapsed=monotonic()-started
    entries=(stage/"entries").read_text().splitlines()
    assert entries.count("listen_kcbs_iq.py")==entries.count("receive_drm_iq.py")==1
    assert not any(line.startswith("DENY") for line in (stage/"opens").read_text().splitlines()) if (stage/"opens").is_file() else True
    folder=stage/"out"
    report=staging.read(folder/"report.json")
    rx=staging.read(folder/"radio/report.json")
    assert report["receiver_report_sha256"]==staging.file_hash(folder/"radio/report.json")
    assert report["iq_sha256"]==previous_audit["iq"] and report["consumed_sample_pairs"]==2398720
    assert not report["verified_audio_words"] and not report["verified_audio_files"]
    clock=rx["diversity"]["sample_clock_recovery"]
    assert clock["status"]=="insufficient_clock_evidence" and not clock["arms"]
    sys.path.insert(0,str(HERE.parents[2]))
    from run import checked_snapshot,stats
    native=folder/"radio/diversity/transport"
    coverage=stats(native,checked_snapshot(native,{}))
    expected=previous_audit["transports"]["diversity/transport"]
    assert all(coverage["hashes"][name]==digest for name,digest in expected["sha256"].items() if name in coverage["hashes"])
    assert set(coverage["hashes"])<=set(expected["sha256"]) and coverage["all_direct_words"]==8376
    waveforms={}
    for role in ("speech","music"):
        row,=report[role]["files"]
        file=folder/row["file"]
        saved=staging.WORK/f"3205-{role}.wav"
        digest=staging.file_hash(file)
        assert digest==row["sha256"]==previous_audit["audio"][role]["sha256"]==staging.file_hash(saved)
        audio,rate=sf.read(file,dtype="int16")
        old,old_rate=sf.read(saved,dtype="int16")
        assert rate==old_rate==32000 and len(audio)==6297600 and np.array_equal(audio,old)
        waveforms[role]=dict(wav_sha256=digest,signed_pcm_sha256=sha256(audio.astype("<i2",copy=False)).hexdigest(),
                             independently_matched_samples=len(audio),original_delivery=str(saved.relative_to(ROOT)))
    return dict(input_sha256=report["iq_sha256"],consumed_pairs=report["consumed_sample_pairs"],rate=report["sample_rate_hz"],
                elapsed_seconds=elapsed,setup=setup,command=args,entrypoints=entries,verified_complete_evs_words=0,
                clock=clock,coverage=coverage,audio=waveforms,previous=staging.file_hash(previous),
                code=staging.file_hash(Path(__file__)),staging_code=staging.file_hash(Path(staging.__file__)))


if __name__=="__main__":
    import json
    parent=Path(sys.argv[1])
    parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=parent) as temp:
        result=run(Path(temp).resolve())
    (HERE/"results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
