"""Replay the final release's one changed component and all four member native passes."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from replay import CLOCK, HERE, ROOT, MANIFEST, RELEASE, SOURCE, digest

FINAL = "33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871"
COMMIT = "36598a1211498308b5554d28d75f805fb3818dc8"
CHANGED = "scripts/drm_sample_clock.py"
PREVIOUS = "1925e5421df4ea68a42a886d79e6c0a5f9dcb1292ce7ac69c8ffa9fe01093175"


def main(stage):
    checkout_manifest = str(MANIFEST.relative_to(ROOT))
    release = subprocess.check_output(["git","show",f"{COMMIT}:{checkout_manifest}"],cwd=ROOT)
    assert sha256(release).hexdigest() == FINAL
    current = json.loads(release)
    old = release.replace(current[CHANGED].encode(),PREVIOUS.encode())
    assert sha256(old).hexdigest() == RELEASE
    prior = json.loads(old)
    assert {p for p in prior if prior[p] != current[p]} == {CHANGED} and prior.keys()==current.keys()
    package = stage / "package"
    for name,pin in current.items():
        artifact = package / name
        artifact.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT / name,artifact)
        assert digest(artifact)==pin
    sys.path.insert(0,str(package / "scripts"))
    from drm_sample_clock import clock_passes, nominal_channel
    from receive_drm_iq import corrected_passes, extract
    positive = json.loads((CLOCK / "wide/native.json").read_bytes())
    negative = json.loads((CLOCK / "member-direction/results.json").read_bytes())
    dreaming = ROOT / "work/dream-clear-control/dream"
    assert digest(SOURCE)==positive["iq_sha256"]==negative["original_iq_sha256"]
    assert digest(dreaming)==positive["dream_sha256"]
    channel = stage / "channel.wav"
    metadata = extract(SOURCE,channel,0.)
    assert metadata["source_frames"] == 60341413
    assert nominal_channel(channel,stage) == channel
    out = stage / "radio"
    (out / "diversity").mkdir(parents=True)
    started = time.monotonic()
    study, profiles = clock_passes(channel,SOURCE,out,dreaming,stage,corrected_passes)
    assert study["status"] == "qualified_passes" and len(profiles)==4
    assert study["survey_input_sha256"]==positive["iq_sha256"] and study["channel_input_sha256"]==digest(channel)
    assert study["nominal_input_sha256"]==study["channel_input_sha256"]
    assert study["centered_iq_sha256"]==positive["centered_sha256"]==negative["nominal_centered_sha256"]
    record = {}
    for arm in study["arms"]:
        pos = arm["sign"]=="measured"
        ref = positive if pos else negative
        assert arm["corrected_iq_sha256"] == ref["treated_iq_sha256" if pos else "corrected_sha256"]
        assert arm["actual_ratio"] == ref["actual_ratio" if pos else "ratio"]
        assert arm["output_frames"] == ref["output_frames"] and arm["source_zero_frame"]==0
        assert arm["applied_ppm"]==ref["applied_ppm"]
        expected = ref["new_profiles" if pos else "profiles"]
        checked = {}
        for row in arm["passes"]:
            assert row["identity_accepted"]
            station = out / row["directory"] / "rf"
            known = expected[row["profile"]]
            wire = digest(station / "msc.bin")
            fac = digest(station / "signalling.bits")
            assert wire==known["msc_sha256"]==row["msc_sha256"]
            assert fac==known["fac_sha256"]==row["signalling_sha256"]
            assert row["native_rows"]==known["rows"] and row["crc_valid_packets"]==known["crc_valid_packets"]
            checked[row["profile"]] = dict(msc_sha256=wire,fac_sha256=fac,native_rows=row["native_rows"],
                                           crc_valid_packets=row["crc_valid_packets"])
        record[arm["sign"]] = dict(signed_rate_ppm=arm["applied_ppm"],corrected_iq_sha256=arm["corrected_iq_sha256"],passes=checked)
    result = dict(audit="component replay on the complete member IQ",code_sha256=digest(Path(__file__)),
                  previous_manifest=RELEASE,final_manifest=FINAL,final_commit=COMMIT,
                  source_file_sha256=positive["iq_sha256"],consumed_original_iq_frames=metadata["source_frames"],
                  equal_manifest_entries=len(prior)-1,changed_path=CHANGED,changed_sha256=current[CHANGED],
                  earlier_sha256=prior[CHANGED],dream_sha256=digest(dreaming),survey=study["survey"],
                  channel_sha256=digest(channel),nominal_equals_received_12k_channel=True,
                  centered_iq_sha256=study["centered_iq_sha256"],native=record,elapsed_seconds=time.monotonic()-started)
    (HERE / "final-component.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("Final clock component matched four independent complete native MSC and FAC pairs.",flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(dir="/dev/shm",prefix="member-final-component-") as stage:
        main(Path(stage))
