"""Verify native wire, signed music, station speech and lossless copies after reception."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
import subprocess
from pathlib import Path
import sys
import traceback

import numpy as np
import soundfile as sf

from replay import CLOCK, FIELD, FINAL, HERE, OLD, ROOT, SOURCE, digest

sys.path.insert(0, str(ROOT / "examples/receiver-control/reacquisition"))
from check import checked_snapshot


def load(path):
    return json.loads(path.read_bytes())


def module(name, source):
    spec = spec_from_file_location(name, source)
    result = module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def signed(data):
    return sha256(np.asarray(data, dtype="<i2").tobytes()).hexdigest()


def transform_evidence(previous, current, group, reference):
    """Read the directly received mode octets from every complete group."""
    narrow = CLOCK.parent / "narrow-lines"
    survey = ROOT / "examples/dec01/direct-acoustics/korean-readback/mode-survey/survey.py"
    # Both historic studies have a different top-level module named survey.
    # Restore the import search path and name before loading other audit code.
    prior_search = sys.path[:]
    prior_survey = sys.modules.pop("survey", None)
    try:
        sys.path.insert(0, str(narrow))
        music = module("member_transform_census", narrow / "member_audio.py")
        sys.path.insert(0, str(survey.parent))
        header = module("member_evs_mode_table", survey)
    finally:
        sys.path[:] = prior_search
        sys.modules.pop("survey", None)
        if prior_survey is not None:
            sys.modules["survey"] = prior_survey
    table = header.stock_signalling_table()
    before = music.transform_groups(previous / "direct-slots.npz", header, table)
    after = music.transform_groups(current / "direct-slots.npz", header, table)
    assert all(after[c] == record for c, record in before.items())
    assert after.keys() - before.keys() == {group}
    assert len(before) == load(narrow / "member-audio.json")["complete_transform_only_groups"]
    tcx, hq, carried = after[group]
    assert carried == reference["group_direct_22octet_sha256"]
    assert {"HQ": hq, "TCX20": tcx} == reference["mode_counts"]
    return dict(prior_groups=len(before), complete_groups=len(after), added_counter=group,
                added_group_modes={"HQ": hq, "TCX20": tcx},
                all_hq=sum(t == 0 for t, h, digest in after.values()),
                all_tcx20=sum(h == 0 for t, h, digest in after.values()),
                mixed=sum(t > 0 and h > 0 for t, h, digest in after.values()))


def native(radio, reception, pos, neg, baseline):
    now = radio / "diversity/transport"
    old = FIELD / "narrow-runtime/member/radio/diversity/transport"
    hashes = {name:digest(now / name) for name in pos["combined"]["hashes"]}
    assert hashes == pos["combined"]["hashes"]
    assert {name:digest(old / name) for name in hashes} == pos["baseline"]["hashes"] == baseline["native_archives"]
    clock = reception["diversity"]["sample_clock_recovery"]
    assert clock["status"] == "combined" and clock["survey"]["qualified"]
    assert clock["centered_iq_sha256"] == pos["centered_sha256"] == neg["nominal_centered_sha256"]
    assert clock["survey"]["discovery_ppm"] == pos["applied_ppm"]
    arms = {}
    for arm in clock["arms"]:
        sign = arm["sign"]
        ref = pos if sign == "measured" else neg
        key = "new_profiles" if sign == "measured" else "profiles"
        assert arm["corrected_iq_sha256"] == ref["treated_iq_sha256" if sign == "measured" else "corrected_sha256"]
        assert arm["actual_ratio"] == ref["actual_ratio" if sign == "measured" else "ratio"]
        assert arm["output_frames"] == ref["output_frames"] and arm["applied_ppm"] == ref["applied_ppm"]
        assert arm["source_zero_frame"] == 0 and arm["clipped_components"] == ref["clipped" if sign == "measured" else "clipped_components"]
        assert arm["status"] == "combined"
        passes = {}
        for profile in arm["passes"]:
            wanted = ref[key][profile["profile"]]
            assert profile["transport_status"] == "combined"
            folder = radio / profile["directory"] / "rf"
            assert digest(folder / "msc.bin") == wanted["msc_sha256"] == profile["msc_sha256"]
            assert digest(folder / "signalling.bits") == wanted["fac_sha256"] == profile["signalling_sha256"]
            assert profile["native_rows"] == wanted["rows"] and profile["crc_valid_packets"] == wanted["crc_valid_packets"]
            evidence = load(folder / "manifest.json")
            descriptor = evidence["sample_clock_input"]
            assert all(evidence["temporary_source"][k] == v for k,v in descriptor.items())
            assert descriptor["sha256"] == arm["corrected_iq_sha256"] and descriptor["source_zero_frame"] == 0
            assert descriptor["sign"] == sign and digest(Path(evidence["temporary_source"]["original_iq"])) == pos["iq_sha256"]
            passes[profile["profile"]] = dict(msc=wanted["msc_sha256"],fac=wanted["fac_sha256"],
                native_rows=wanted["rows"],crc_valid_packets=wanted["crc_valid_packets"])
        assert set(passes) == {"wiener","linear-time"}
        arms[sign] = dict(ppm=arm["applied_ppm"],ratio=arm["actual_ratio"],iq_sha256=arm["corrected_iq_sha256"],
                          clipped_iq_components=arm["clipped_components"],passes=passes)
    assert set(arms) == {"measured","inverted"}
    snap = checked_snapshot(now, {})
    for name in ("packets","units","groups"):
        assert len(getattr(snap,name)) == pos["combined"][name]
    for path,pin in baseline["retained_wire_counterparts"].items():
        assert digest(radio / path) == pin
    assert all(Path(p).is_relative_to(radio) for p in snap.ordered_ticks)
    assert len(snap.ordered_ticks) == len(baseline["retained_wire_counterparts"]) + 4
    expected_wires = pos["combined"]["wire_witnesses"] + neg["combined"]["wire_witnesses"] - baseline["wire_checks"]
    assert snap.wire_checks == expected_wires
    old_tables = {}
    with np.load(old / "packets.npz",allow_pickle=False) as d:
        rows,cols = np.nonzero(d["packet_ok"])
        tick = d["ticks"]
        old_tables["packets"] = {(int(tick[r]),int(c)): raw.tobytes()
                                 for r,c,raw in zip(rows,cols,d["packets"][rows,cols],strict=True)}
    with np.load(old / "data_units.npz",allow_pickle=False) as d:
        old_tables["units"] = {int(t):v.tobytes() for t,v in zip(3*d["counters"].astype(np.int64)+d["phases"],d["du"],strict=True)}
    with np.load(old / "groups.npz",allow_pickle=False) as d:
        old_tables["groups"] = {int(t):v.tobytes() for t,v in zip(d["counters"],d["du"],strict=True)}
    added = {}
    for kind,table in old_tables.items():
        actual = getattr(snap,kind)
        assert all(actual[i] == payload for i,payload in table.items())
        added[kind] = sorted(actual.keys() - table.keys())
    assert added["units"] == pos["new_units"] and added["groups"] == pos["new_groups"]
    assert added["packets"] == [(r["tick"],r["ordinal"]) for r in pos["new_packets"]]
    for row in pos["new_packets"]:
        key = row["tick"],row["ordinal"]
        assert sha256(snap.packets[key]).hexdigest() == row["payload_sha256"]
        witnesses = [str(Path(p).relative_to(radio)) for p in snap.witnesses[key]]
        assert witnesses and all("clock-measured-" in p for p in witnesses)
    with np.load(old / "direct-slots.npz",allow_pickle=False) as a, np.load(now / "direct-slots.npz",allow_pickle=False) as b:
        before,after = a["ticks"],b["ticks"]
        ix = np.searchsorted(after,before)
        np.testing.assert_array_equal(after[ix],before)
        mask,m = a["direct_octet_mask"],b["direct_octet_mask"]
        assert not (mask & ~m[ix]).any()
        np.testing.assert_array_equal(a["direct_octets"][mask],b["direct_octets"][ix][mask])
        prior = (before[:,None]*20 + np.arange(20))[mask.sum(axis=2) == 22]
        coords = (after[:,None]*20 + np.arange(20))[m.sum(axis=2) == 22]
        assert len(prior) == 67224 and len(coords) == 67264 and len(np.setdiff1d(prior,coords)) == 0
        assert np.setdiff1d(coords,prior).tolist() == pos["new_22octet_words"]
        assert int(m.sum()-mask.sum()) == pos["new_direct_octets"] == 880
        extra = pos["new_groups"][0]; j = np.searchsorted(after,3*extra+np.arange(3))
        direct_group = sha256(b["direct_octets"][j][m[j]].tobytes()).hexdigest()
    return coords, prior, dict(transport_sha256=hashes,prior_wire_files=len(baseline["retained_wire_counterparts"]),
                               all_verified_wire_files=len(snap.ordered_ticks),all_checked_packet_crc_witnesses=snap.wire_checks,
                               native_coverage=snap.coverage,source_arm=arms,added=added,old_direct_octets_checked=int(mask.sum()),
                               new_direct_octets=pos["new_direct_octets"],new_22octet_words=pos["new_22octet_words"],
                               all_22octet_words=len(coords),prior_22octet_words=len(prior),
                               group_body_sha256=sha256(snap.groups[extra]).hexdigest(),group_direct_sha256=direct_group,
                               discovery_and_holdout=clock["survey"])


def verify_audio(out, doc, role, coords, prior, ref, old):
    item, = doc[role]["files"]
    path = out / item["file"]
    assert digest(path) == item["sha256"]
    first = item["first_native_tick"]*20 + item["first_slot"]
    assert first == int(coords[0]) == int(prior[0])
    with sf.SoundFile(path) as f:
        assert f.channels == 1 and f.subtype == "PCM_16" and f.samplerate == 32000
        pcm = f.read(dtype="int16").reshape(-1,640)
    assert pcm.size == 43712000 and int(coords[-1]) == first+len(pcm)-1
    present = np.zeros(len(pcm),bool)
    for start,count in item["received_ranges"]:
        assert count>0 and not present[start:start+count].any()
        present[start:start+count] = True
    np.testing.assert_array_equal(first+np.flatnonzero(present), coords)
    assert not pcm[~present].any()
    peak = max(-int(pcm.min()),int(pcm.max()))
    assert peak < 32767
    result = dict(wav_sha256=item["sha256"],signed_pcm_sha256=signed(pcm),samples=pcm.size,first_native_word=first,
                  received_words=len(coords),remaining_gap_samples=int((~present).sum())*640,maximum_signed_magnitude=peak)
    if role == "music":
        assert doc[role]["bass_phase_policy"] == "broadband_anchored_quadrature_120ms"
        oldfile = ROOT / old["music"]["complete_lossless_copy"]["file"]
        assert digest(oldfile) == ref["baseline_signed_file_sha256"]
        oldpcm,rate = sf.read(oldfile,dtype="int16")
        assert rate == 32000 and signed(oldpcm) == old["music"]["signed_pcm_sha256"]
        oldpcm = oldpcm.reshape(pcm.shape)
        certified_runs = {r["first"]:r for r in ref["full_context_runs"]}
        unchecked = set(certified_runs)
        runs = []
        for group in np.split(coords,np.where(np.diff(coords)>1)[0]+1):
            lo = int(group[0]); segment = slice(lo-first,int(group[-1])-first+1)
            samples = pcm[segment]
            if lo in certified_runs:
                proof = certified_runs[lo]
                assert len(group) == proof["words"] and signed(samples) == proof["signed_sample_sha256"]
                unchecked.remove(lo)
                source = "updated separate quadrature research renderer"
            else:
                np.testing.assert_array_equal(samples,oldpcm[segment])
                source = "prior full-file independently verified stable music"
            runs.append(dict(first=lo,words=len(group),signed_pcm_sha256=signed(samples),reference=source))
        assert not unchecked
        origin = ref["start_native_word"]-first
        clip = pcm[origin:origin+ref["excerpt_words"]].ravel()
        assert signed(clip) == ref["excerpt_signed_pcm_sha256"]
        independent = CLOCK / "wide" / ref["file"]
        assert digest(independent) == ref["flac_sha256"]
        expected,fs = sf.read(independent,dtype="int16")
        assert fs == 32000
        np.testing.assert_array_equal(clip,expected)
        new = np.setdiff1d(coords,prior)-first
        assert signed(pcm[new]) == ref["new_word_signed_pcm_sha256"]
        assert np.count_nonzero(pcm[new]) == ref["restored_nonzero_samples"]
        compare = HERE / "music-restored-12s.flac"
        sf.write(compare,clip,32000,subtype="PCM_16")
        decoded,fs = sf.read(compare,dtype="int16")
        assert fs == 32000
        np.testing.assert_array_equal(decoded,expected)
        research_path = HERE / "music-reference.json"
        research = load(research_path)
        assert research["iq_sha256"] == doc["iq_sha256"]
        assert research["projection_sha256"] == doc["music"]["projection_sha256"]
        assert research["first_native_word"] == first and research["received_words"] == len(coords)
        assert research["samples"] == pcm.size and research["silence_samples"] == result["remaining_gap_samples"]
        assert research["signed_pcm_sha256"] == result["signed_pcm_sha256"]
        assert [(r["first"], r["words"], r["signed_pcm_sha256"]) for r in runs] == [
            (r["first"], r["words"], r["signed_pcm_sha256"]) for r in research["natural_runs"]]
        result.update(all_samples_independently_verified=pcm.size,verified_runs=runs,
            remaining_zero_gap_samples=result["remaining_gap_samples"],restored_nonzero_samples=int(np.count_nonzero(pcm[new])),
            signed_restored_pcm_sha256=signed(pcm[new]),excerpt_file=compare.name,excerpt_sha256=digest(compare),
            excerpt_signed_pcm_sha256=signed(clip),excerpt_origin_word=ref["start_native_word"],
            independent_reference=digest(research_path))
    else:
        assert doc[role]["profile"] == "station_adapted_bundled_pitch_speech"
        for key in ("gain","harmonic_gain","harmonic_peak","harmonic_words","station_peak","station_source_sha256","station_model_sha256","bundled_sha256"):
            result[key] = item[key]
        assert item["station_peak"] == peak and item["harmonic_words"] > 0
        assert item["station_model_sha256"] == digest(ROOT/"models/kcbs-station-speech-v1.npz")
        station_prior = load(OLD.parent / "station/full-peer.json")
        baseline_file = ROOT / "work/original-iq-listening/member-3205-station-speech.flac"
        assert digest(baseline_file) == station_prior["member_flac"]
        oldpcm,fs = sf.read(baseline_file,dtype="int16")
        assert fs == 32000 and signed(oldpcm) == station_prior["member"]["signed_pcm"]
        oldpcm = oldpcm.reshape(pcm.shape)
        previous = np.isin(first+np.arange(len(pcm)),prior)
        gained = present & ~previous
        assert not oldpcm[~previous].any()
        result["same_IQ_prior_station_comparison"] = dict(prior_flac_sha256=digest(baseline_file),
            old_supported_samples_changed=int(np.count_nonzero(pcm[previous] != oldpcm[previous])),
            newly_supported_nonzero_samples=int(np.count_nonzero(pcm[gained])),
            newly_supported_sample_slots=int(gained.sum())*640,restored_signed_pcm_sha256=signed(pcm[gained]))
        research_path = HERE / "speech-reference.json"
        research = load(research_path)
        assert research["iq_sha256"] == doc["iq_sha256"]
        assert research["projection_sha256"] == doc["speech"]["projection_sha256"]
        assert research["first_native_word"] == first and research["received_words"] == len(coords)
        assert research["base_wav_sha256"] == item["bundled_sha256"]
        assert research["harmonic_wav_sha256"] == item["station_source_sha256"]
        assert research["eligible_harmonic_words"] == item["harmonic_words"]
        assert research["station_wav_sha256"] == item["sha256"]
        assert research["station_signed_pcm_sha256"] == result["signed_pcm_sha256"]
        assert research["restored_signed_pcm_sha256"] == signed(pcm[gained])
        assert research["remaining_silent_samples"] == result["remaining_gap_samples"]
        assert research["samples"] == pcm.size
        result.update(all_samples_independently_verified=pcm.size, independent_reference=digest(research_path))
    lib = module("member_prior_verification",OLD / "verify.py")
    dest = ROOT / "work/original-iq-listening" / ("member-3205-sample-clock-" + ("music" if role=="music" else "station-speech") + ".flac")
    result["complete_lossless_copy"] = lib.save_complete_music(path,dest,result)
    return result


def audit_probes(stage, native_binary):
    """Probe existing additional media with the same Python and glibc guards after reception."""
    private = native_binary.parent
    output = stage / "delivery"
    log = stage / "post-run-open-probes"
    # A repeat must start its own probe record while preserving the receiver's open log.
    log.unlink(missing_ok=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
        LD_LIBRARY_PATH=str(private), LD_PRELOAD=str(private / "guard.so"), PYTHONPATH=str(stage / "member/guard"),
        KCBS_AUDIT_IQ=str(stage / "input.wav"), KCBS_AUDIT_OUTPUT=str(output), KCBS_AUDIT_ENTRYPOINTS=str(stage / "probe-entries"),
        KCBS_ENTRIES=str(stage / "probe-native-entries"), KCBS_STAGE=str(stage), KCBS_EXCLUDED_CHECKOUT=str(ROOT),
        KCBS_GRAPH=str(stage / "unavailable.onnx"), KCBS_OPEN_LOG=str(log))
    inputs = [SOURCE,ROOT/"work/original-iq-listening/member-3205-music.flac",FIELD/"simulcast-validation/6100-12k.cf32",
              ROOT/"models/kcbs-korean-acoustic-layer9.onnx"]
    assert all(path.is_file() for path in inputs)
    code = """import ctypes, errno, os, sys
c=ctypes.CDLL(None,use_errno=True)
c.fopen.argtypes=[ctypes.c_char_p,ctypes.c_char_p]
c.fopen.restype=ctypes.c_void_p
for path in sys.argv[1:]:
    try: open(path,'rb')
    except PermissionError: pass
    else: raise RuntimeError('Python opened excluded input')
    ctypes.set_errno(0)
    assert c.fopen(os.fsencode(path),b'rb') is None and ctypes.get_errno()==errno.EACCES
"""
    subprocess.run([sys.executable,"-B","-c",code,*map(str,inputs)],env=env,cwd=stage/"package",check=True)
    lines = log.read_text().splitlines()
    assert lines == ["DENY\tcheckout\t" + str(path.resolve()) for path in inputs]
    return dict(python_existing_inputs_denied=len(inputs),libc_existing_inputs_denied=len(inputs),
                excluded=[str(path.relative_to(ROOT)) for path in inputs])


def main(stage):
    out = stage / "delivery"
    native_dir = out / "radio"
    ref = load(CLOCK / "wide/restoration.json")
    positive = load(CLOCK / "wide/native.json")
    negative = load(CLOCK / "member-direction/results.json")
    old = load(OLD / "results.json")
    doc = load(out / "report.json")
    radio = load(native_dir / "report.json")
    measurement = load(stage / "run.json")
    assert measurement["launcher_sha256"] == digest(HERE / "replay.py")
    assert measurement["manifest_sha256"] == FINAL
    assert measurement["verified_manifest_files"] == measurement["package_files"] == 120
    measurement["postrun_existing_file_probes"] = audit_probes(stage,Path(radio["dream"]))
    assert digest(native_dir / "report.json") == doc["receiver_report_sha256"]
    iq = Path(radio["source"])
    assert iq == stage / "input.wav" and digest(iq) == doc["iq_sha256"] == old["input_sha256"] == digest(SOURCE)
    spec = sf.info(iq)
    assert spec.frames == doc["consumed_sample_pairs"] == radio["consumed_sample_pairs"] == 60341413
    assert spec.channels==2 and spec.samplerate==doc["sample_rate_hz"]==44100
    assert doc["services"] == old["services"] and not doc["verified_audio_files"] and not doc["verified_audio_words"]
    coords,prior,transport = native(native_dir,radio,positive,negative,old)
    assert transport["group_body_sha256"] == ref["group_body_sha256"]
    assert transport["group_direct_sha256"] == ref["group_direct_22octet_sha256"]
    transport["transform_only"] = transform_evidence(
        FIELD / "narrow-runtime/member/radio/diversity/transport", native_dir / "diversity/transport",
        ref["group_counter"], ref)
    assert all(doc[role]["projection_sha256"] == transport["transport_sha256"]["direct-slots.npz"] for role in ("speech","music"))
    print(f"Checked {transport['all_checked_packet_crc_witnesses']} native packet observations and "
          f"{len(coords)} carried words.", flush=True)
    audio = {}
    for role in ("music", "speech"):
        audio[role] = verify_audio(out, doc, role, coords, prior, ref, old)
        print(f"Verified {role} WAV and FLAC across {audio[role]['samples']} signed samples.", flush=True)
    result = dict(current_replay_tool_sha256=digest(HERE / "replay.py"),verification=digest(HERE / "verify.py"),run=measurement,
                  sealed_positive=digest(CLOCK / "wide/native.json"),sealed_inverted=digest(CLOCK / "member-direction/results.json"),
                  sealed_quadrature=digest(CLOCK / "wide/restoration.json"),sealed_previous=digest(OLD / "results.json"),
                  iq_sha256=doc["iq_sha256"],consumed_iq_frames=spec.frames,sample_rate=spec.samplerate,services=doc["services"],
                  verified_complete_evs_words=doc["verified_audio_words"],radio_report_sha256=digest(native_dir / "report.json"),
                  programme_report_sha256=digest(out / "report.json"),transport=transport,audio=audio)
    (HERE / "results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("Whole signed music and regenerated station speech verified.",flush=True)


if __name__ == "__main__":
    progress = FIELD / "narrow-runtime/member-clock-verification.log"
    with progress.open("w") as log:
        print("Isolated receiver returned; checking its complete delivery.", file=log, flush=True)
        try:
            main(Path(sys.argv[1]))
        except Exception:
            traceback.print_exc(file=log)
            raise
        print("Complete delivery verified.", file=log)
