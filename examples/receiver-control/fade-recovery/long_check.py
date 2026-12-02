"""Audit full-length pilot-centered receivers against published native observations."""
import argparse
import csv
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
PEER = HERE.parent / "programme-listening"
sys.path.insert(0, str(PEER))
import member_groups
from verify import check_wav

spec = spec_from_file_location("long_native_audit", HERE.parent/"long-broadcast/verify.py")
native = module_from_spec(spec)
spec.loader.exec_module(native)
from check import compare, checked_snapshot
from extract_iq_channel import extract
from long_text import certify
from track_drm_pilots import derotate, pilot_offsets

REGISTER = "f1907edb49c6364310b19690fdaad7328137ce0091a8416a4a4eddb665ea5c2c"


def check_centered_input(iq, radio, recovery):
    """Rebuild the temporary pilot-centered input identified by the native RF logs."""
    manifests = [radio/"rf/manifest.json", *sorted(radio.glob("diversity/*/rf/manifest.json"))]
    inputs = Counter()
    for manifest in manifests:
        record = native.read(manifest)
        source = Path(record["source"])
        if source != iq and source.name not in {"channel.wav", "pilot-centered.wav"}:
            raise ValueError("Unknown derived channel in the native RF log")
        inputs[source.name] += 1
    if inputs["pilot-centered.wav"] != len(recovery["passes"]):
        raise ValueError("Native RF logs disagree with the centered passes")
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        source = iq
        metadata = radio/"channel.json"
        if metadata.is_file():
            expected = native.read(metadata)
            source = folder/"channel.wav"
            actual = extract(iq,source,expected["offset_hz"])
            del actual["output"]
            if actual != expected:
                raise ValueError("Reconstructed IQ channel geometry differs")
        offset, tracking = pilot_offsets(source)
        if tracking != recovery["tracking"] or offset != recovery["subtracted_carrier_offset_hz"]:
            raise ValueError("Original IQ pilot measurements differ")
        centered = folder/"pilot-centered.wav"
        clipped = derotate(source,centered,offset)
        hashed = native.digest(centered)
        if hashed != recovery["centered_iq_sha256"] or clipped != recovery["clipped_components"]:
            raise ValueError("Recovered pilot-centered IQ differs from the native run")
    return dict(rf_input_counts=dict(inputs),reconstructed_centered_iq_sha256=hashed,
                identical_tracking=True,clipped_iq_components=clipped)


def full_slots(path):
    with np.load(path, allow_pickle=False) as archive:
        ticks, words, mask = (archive[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    return ticks, words, mask


def verify_projection(old, new):
    old_ticks, old_words, old_mask = full_slots(old)
    ticks, words, mask = full_slots(new)
    idx = np.searchsorted(ticks, old_ticks)
    np.testing.assert_array_equal(ticks[idx], old_ticks)
    if np.any(~mask[idx] & old_mask):
        raise ValueError("Lost a previously received octet")
    np.testing.assert_array_equal(old_words[old_mask], words[idx][old_mask])
    def continuous(t, m):
        row, slot = np.nonzero(m.sum(axis=2)==22)
        coords = 20*t[row]+slot
        spans = np.split(coords, np.flatnonzero(np.diff(coords)!=1)+1) if len(coords) else []
        return coords, max(map(len,spans),default=0)
    before, longest_old = continuous(old_ticks,old_mask)
    after, longest_new = continuous(ticks,mask)
    if len(np.setdiff1d(before,after)):
        raise ValueError("Lost an observed word")
    return dict(old_words=len(before), new_words=len(after), added_words=len(after)-len(before),
                old_longest_words=longest_old,new_longest_words=longest_new,
                old_direct_octets=int(old_mask.sum()),new_direct_octets=int(mask.sum())), after


def added_headers(projection, counters, table):
    ticks, words, masks = full_slots(projection)
    categories = Counter()
    records = []
    for c in counters:
        t = 3*c + np.arange(3)
        ix = np.searchsorted(ticks,t)
        np.testing.assert_array_equal(ticks[ix],t)
        if not masks[ix,:,0].all():
            raise ValueError("New complete group lacks a directly observed mode octet")
        counts = Counter(native.decode_header(int(mode),table)[1] for mode in words[ix,:,0].ravel())
        if set(counts)=={"TCX20","HQ"}:
            category = "mixed_tcx20_hq"
        elif set(counts)=={"HQ"}:
            category = "all_hq"
        elif set(counts)=={"TCX20"}:
            category = "all_tcx20"
        elif "ACELP" in counts and set(counts)<={"ACELP","TCX20","HQ"}:
            category = "contains_acelp"
        else:
            category = "has_other_or_unknown_core"
        categories[category]+=1
        records.append(dict(native_counter=c,group_class=category,mode_counts=dict(counts)))
    return records,categories


def ledger_comparison(output):
    historical = PEER / "member-transform-groups.csv"
    current = output / "member-transform-groups.csv"
    def rows(path):
        with path.open(newline="") as stream:
            records = list(csv.DictReader(stream))
        by_counter = {row["counter"]: row for row in records}
        if len(by_counter)!=len(records):
            raise ValueError("Duplicate native group in listening ledger")
        return by_counter
    previous, now = rows(historical), rows(current)
    fields = ("first_native_word", "group_class", "tcx20_words", "hq_words", "observed_octets_sha256")
    if any(key not in now or any(old[f]!=now[key][f] for f in fields) for key,old in previous.items()):
        raise ValueError("Known transform-only member groups changed class or observed octets")
    return dict(previous_groups=len(previous),new_groups=len(now),previous_sha256=native.digest(historical),
                current_sha256=native.digest(current),identical_class_and_observed_octets=len(previous),
                identical_listening_offsets=sum(old["music_wav_ranges"]==now[key]["music_wav_ranges"]
                                               for key,old in previous.items()),
                added_counters=sorted(map(int,now.keys()-previous.keys())))


def run(folder, output):
    if native.digest(HERE/"long-protocol.md")!=REGISTER:
        raise ValueError("Changed coverage protocol")
    output.mkdir(parents=True,exist_ok=True)
    folder=folder.resolve()
    sources=native.read(HERE.parent/"long-broadcast/receptions.json")
    table=native.stock_signalling_table()
    rows={}
    for key,name in [("nov28","member-centered"),("nov27","nov27-centered")]:
        expected=sources[key]
        before=native.FIELD/native.SOURCES[key][0]/"receiver/diversity/transport"
        dest=folder/name
        report=native.read(dest/"report.json")
        if report["iq_sha256"]!=expected["source_sha256"] or report["consumed_sample_pairs"]!=expected["raw_pairs"]:
            raise ValueError("Changed source identity or consumed sample count")
        radio=dest/"radio"
        receiver=native.read(radio/"report.json")
        if native.digest(radio/"report.json")!=report["receiver_report_sha256"]:
            raise ValueError("Native report changed after delivery")
        iq=native.FIELD/native.SOURCES[key][0]/"3205.wav"
        info=sf.info(iq)
        if (native.digest(iq)!=report["iq_sha256"] or Path(receiver["source"]).resolve()!=iq or
                info.frames!=report["consumed_sample_pairs"] or info.samplerate!=report["sample_rate_hz"] or
                info.channels!=2 or receiver["consumed_sample_pairs"]!=info.frames):
            raise ValueError("Original IQ bytes, full stereo extent or native receiver input disagree")
        selection=receiver["diversity"]
        tr=radio/selection["transport_directory"]
        projection=radio/selection["direct_slots"]["file"]
        if native.digest(before/"direct-slots.npz")!=expected["coverage"]["combined"]["projection_sha256"]:
            raise ValueError("Different baseline native reception")
        certificates=[certify(dest,sub,folder/"pre-delivery-certificates"/name)
                      for sub in ("transport","diversity/transport")]
        coverage,coords=verify_projection(before/"direct-slots.npz",projection)
        cache={}
        packets=compare(checked_snapshot(before,cache),checked_snapshot(tr,cache))
        summary, independent_coords=native.composition(tr,projection,table,cache)
        np.testing.assert_array_equal(coords,independent_coords)
        added_groups, added_by_class = added_headers(projection,packets["added_group_counters"],table)
        old_classes = expected["coverage"]["combined"]["classes"]
        if any(count-old_classes[k]!=added_by_class[k] for k,count in summary["classes"].items()):
            raise ValueError("New native group classes disagree with whole-capture composition")
        wavs={}
        for profile in ("speech","music"):
            audition=report[profile]
            if audition["projection_sha256"]!=summary["projection_sha256"]:
                raise ValueError("Listening source disagrees with native reception")
            all_ranges=[]
            wavs[profile]=[]
            for entry in audition["files"]:
                first=20*entry["first_native_tick"]+entry["first_slot"]
                all_ranges.extend(np.arange(first+off,first+off+n) for off,n in entry["received_ranges"])
                wavs[profile].append(check_wav(dest/entry["file"],entry))
            np.testing.assert_array_equal(np.concatenate(all_ranges),coords)
        capture_seconds=report["consumed_sample_pairs"]/report["sample_rate_hz"]
        received_seconds=len(coords)/50
        timeline=dict(capture_seconds=capture_seconds,received_seconds=received_seconds,
                      received_percent=100*received_seconds/capture_seconds,rate_hz=report["sample_rate_hz"],
                      native_word_clock_start=int(coords[0]),native_word_clock_end=int(coords[-1]),
                      contiguous_runs=int(1+np.count_nonzero(np.diff(coords)!=1)),
                      gap_seconds=(int(coords[-1]-coords[0])+1-len(coords))/50,
                      longest_run_seconds=coverage["new_longest_words"]/50)
        rows[name]=dict(iq_sha256=report["iq_sha256"],consumed_pairs=report["consumed_sample_pairs"],timeline=timeline,
            listening_report=native.digest(dest/"report.json"),verified_evs_words=report["verified_audio_words"],
            receiver_report=native.digest(radio/"report.json"),
            coverage=coverage,composition=summary,packet_verification=packets,wavs=wavs,
            centering=selection["fade_recovery"], text_certificates=certificates, added_group_details=added_groups)
        rows[name]["replayed_rf_input"] = check_centered_input(iq,radio,selection["fade_recovery"])
        if key=="nov28":
            member_groups.run(dest,output/"member-transform-groups.csv",output/"member-groups.json",
                              dict(source_sha256=expected["source_sha256"],coverage=dict(combined=summary)))
    receipt=dict(protocol=REGISTER,scorer=native.digest(Path(__file__)),certificate_reader=native.digest(HERE/"long_text.py"),
                 member_ledgers=ledger_comparison(output),sources=rows)
    (output/"long-results.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(a.folder,a.output)
