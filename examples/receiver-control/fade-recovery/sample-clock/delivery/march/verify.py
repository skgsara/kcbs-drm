"""Check release, native bytes, text, exact audio clocks and complete signed outputs."""
from collections import Counter
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from replay import COMMIT, HERE, ROOT, SEAL, SOURCE_SHA, sha

CLOCK=HERE.parents[1]
FIELD=ROOT/"work/dec02-spectrum"
HIST=FIELD/"fade-recovery/narrow-lines/transfer/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq"
RADIO=ROOT/"examples/receiver-control/fade-recovery"
sys.path.insert(0,str(RADIO))
from run import checked_snapshot, stats
from direct_kcbs_text import kcbs_identity, scan_assembled_text
from estimate_kcbs_speech import observed
from inspect_drm_signalling import inspect_file

PROTOCOL="a6be59e4a3b5d6552bc327f1a107dde19e8fd36f2dd98c2d7a4ea633e6a29933"


def read(p):return json.loads(p.read_bytes())


def pcm_hash(data):
    return sha256(np.asarray(data,dtype="<i2").tobytes()).hexdigest()


def all_sources(directory,allowed=None):
    cache={}
    for pairs in read(directory/"provenance.json").values():
        for path,index in pairs:
            p=Path(path)
            if p in cache:
                continue
            if allowed is not None: assert p.is_relative_to(allowed)
            service=inspect_file(p.with_name("signalling.bits"))["fac_services"]
            assert kcbs_identity(service)
            cache[p]=service
    return cache


def signed_arms(stage,radio,doc,ref):
    clock=doc["diversity"]["sample_clock_recovery"]
    assert clock["status"]=="combined" and clock["survey"]["qualification"]=="guard_and_pilots"
    assert clock["centered_iq_sha256"]==ref["nominal_centered_sha256"]
    assert clock["survey_input_sha256"]==clock["nominal_input_sha256"]==ref["nominal_iq_sha256"]
    out={}
    for arm in clock["arms"]:
        key=arm["sign"]
        old=ref["arms"][{"measured":"predicted","inverted":"opposite"}[key]]
        assert arm["status"]=="combined"
        assert arm["corrected_iq_sha256"]==old["corrected_sha256"] and arm["applied_ppm"]==old["applied_ppm"]
        assert arm["actual_ratio"]==old["ratio"] and arm["output_frames"]==old["corrected_frames"] and arm["clipped_components"]==old["clipped_components"]
        assert arm["source_zero_frame"]==0 and arm["input_frames"]==10921472
        names={}
        for profile in arm["passes"]:
            name=profile["profile"]
            assert profile["transport_status"]=="combined"
            f=radio/profile["directory"]/"rf"
            earlier=old["profiles"][name]
            assert sha(f/"msc.bin")==profile["msc_sha256"]==earlier["msc_sha256"]
            assert sha(f/"signalling.bits")==profile["signalling_sha256"]==earlier["fac_sha256"]
            assert profile["native_rows"]==earlier["rows"] and profile["crc_valid_packets"]==earlier["crc_valid_packets"]
            manifest=read(f/"manifest.json")
            meta=manifest["sample_clock_input"]
            assert meta["sha256"]==arm["corrected_iq_sha256"] and meta["sign"]==key
            assert all(manifest["temporary_source"][k]==v for k,v in meta.items())
            assert sha(Path(manifest["temporary_source"]["original_iq"]))==SOURCE_SHA
            names[name]=dict(msc_sha256=earlier["msc_sha256"],fac_sha256=earlier["fac_sha256"],
                native_rows=earlier["rows"],crc_valid_packets=earlier["crc_valid_packets"])
        assert set(names)=={"wiener","linear-time"}
        out[key]=dict(ppm=arm["applied_ppm"],sha256=arm["corrected_iq_sha256"],ratio=arm["actual_ratio"],
                      input_pairs=arm["input_frames"],output_pairs=arm["output_frames"],clipped=arm["clipped_components"],
                      same_input_descriptors=True,profiles=names)
    return dict(arms=out,nominal_iq=clock["nominal_input_sha256"],centered=clock["centered_iq_sha256"],
                survey=clock["survey"],survey_input=clock["survey_input"],subtracted_hz=clock["subtracted_carrier_offset_hz"])


def retained(a,b):
    for k in ("packets","units","groups"):
        prior=getattr(a,k);current=getattr(b,k)
        assert all(current.get(i)==value for i,value in prior.items()),k
    return dict(packets=len(a.packets),units=len(a.units),groups=len(a.groups))


def compare_direct(a_path,b_path):
    with np.load(a_path/"direct-slots.npz",allow_pickle=False) as a, np.load(b_path/"direct-slots.npz",allow_pickle=False) as b:
        t,u=a["ticks"],b["ticks"]
        ix=np.searchsorted(u,t)
        np.testing.assert_array_equal(u[ix],t)
        known=a["direct_octet_mask"];new=b["direct_octet_mask"]
        assert not (known&~new[ix]).any()
        np.testing.assert_array_equal(a["direct_octets"][known],b["direct_octets"][ix][known])
        p=set((20*t[:,None]+np.arange(20))[known.sum(axis=2)==22].tolist())
        q=set((20*u[:,None]+np.arange(20))[new.sum(axis=2)==22].tolist())
        assert p<=q
        return dict(earlier_direct_octets=int(known.sum()),new_direct_octets=int(new.sum()-known.sum()),
                    earlier_22octet_words=len(p),new_22octet_words=sorted(q-p))


def checked_radio(radio,report):
    current=radio/"diversity/transport"
    strong=HIST/"comprehensive-filter-union/transport"
    ordinary=HIST/"comprehensive/diversity/transport"
    native_ref=CLOCK/"native-transfer/results.json"
    ref=read(native_ref)
    files=all_sources(current,radio)
    cache={}
    now=checked_snapshot(current,cache)
    expected=ref["arms"]["opposite"]
    actual=stats(current,now)
    assert actual["hashes"]==expected["combined"]["hashes"] and actual["all_direct_words"]==expected["combined"]["all_direct_words"]
    past={}
    for family,folder in (("earlier_fade_only",ordinary),("strongest_prior_fade_and_narrow_lines",strong)):
        sources=all_sources(folder)
        old=checked_snapshot(folder,cache);coverage=stats(folder,old)
        retained(old,now)
        text=scan_assembled_text(folder,sources)
        ret=compare_direct(folder,current)
        past[family]=dict(packets=len(old.packets),units=len(old.units),groups=len(old.groups),
                        wire_checks=old.wire_checks,all_direct_words=coverage["all_direct_words"],
                        crc_text_records=len(text["records"]),text_blocks=text["blocks_checked"],
                        projection_sha256=coverage["hashes"]["direct-slots.npz"],physical_files=len(sources),
                        lost_or_changed_packets_units_groups=0,**ret)
        if folder==strong:
            assert coverage==expected["baseline"]
            assert ret["new_22octet_words"]==expected["direct"]["added_words"]
            assert ret["new_direct_octets"]==expected["direct"]["added_octets"]
            extras=sorted(now.packets.keys()-old.packets.keys())
            assert extras==[(v["tick"],v["ordinal"]) for v in expected["added_packets"]]
            ledger=[]
            for point,entry in zip(extras,expected["added_packets"],strict=True):
                assert sha256(now.packets[point]).hexdigest()==entry["sha256"]
                donor=sorted(str(Path(file).relative_to(radio)) for file in now.witnesses[point])
                assert all("clock-" in p for p in donor)
                ledger.append(dict(tick=point[0],ordinal=point[1],sha256=entry["sha256"],witnesses=donor))
            added_units=sorted(now.units.keys()-old.units.keys()); added_groups=sorted(now.groups.keys()-old.groups.keys())
            assert added_units==expected["added_units"] and added_groups==expected["added_groups"]
    current_text=scan_assembled_text(current,files)
    assert current_text==read(current/"assembled-text.json")
    assert report["diversity"]["assembled_text"]["records"]==len(current_text["records"])
    assert report["audio"]["supplied_words"]==0
    return dict(independent_native_experiment=sha(native_ref),final=actual,old=past,physical_msc_files=len(files),
                final_provenance_sha256=sha(current/"provenance.json"),added_packets=ledger,added_units=added_units,added_groups=added_groups,
                text=dict(certificate_sha256=sha(current/"assembled-text.json"),blocks_checked=current_text["blocks_checked"],
                    records=current_text["records"],extra_complete_text_records=len(current_text["records"])-past["strongest_prior_fade_and_narrow_lines"]["crc_text_records"]),
                verified_complete_evs_words=report["audio"]["supplied_words"])


def audio_info(output,doc,coords):
    info={}
    for role in ("music","speech"):
        lane=doc[role]
        full=[]
        accounted=[]
        for record in lane["files"]:
            f=output/record["file"]
            assert sha(f)==record["sha256"]
            signed,rate=sf.read(f,dtype="int16")
            assert rate==32000 and signed.ndim==1 and len(signed)%640==0
            pcm=signed.reshape(-1,640)
            first=int(record["first_native_tick"])*20+int(record["first_slot"])
            native=first+np.arange(len(pcm))
            mask=np.isin(native,coords)
            declared=np.zeros(len(pcm),bool)
            for start,count in record["received_ranges"]:
                assert 0<=start<start+count<=len(declared) and not declared[start:start+count].any()
                declared[start:start+count]=True
            np.testing.assert_array_equal(declared,mask)
            assert not pcm[~mask].any()
            rails=int(np.count_nonzero((pcm==-32768)|(pcm==32767)))
            peak=max(-int(pcm.min()),int(pcm.max()))
            assert rails==0 and record.get("pcm_rail_samples",rails)==rails
            assert record["silence_samples"]==int((~mask).sum())*640
            if role=="speech":
                assert lane["profile"]=="station_adapted_bundled_pitch_speech"
                assert record["station_peak"]==peak and record["harmonic_words"]>0
                assert record["station_model_sha256"]==sha(output.parent/"models/kcbs-station-speech-v1.npz")
            else:
                assert lane["bass_phase_policy"]=="broadband_anchored_quadrature_120ms"
            accounted.extend(native[mask].tolist())
            full.append(dict(file=record["file"],wav_sha256=record["sha256"],signed_pcm_sha256=pcm_hash(signed),
                samples=len(signed),peak=peak,rails=rails,nonzero=int(np.count_nonzero(signed)),first_native_word=first,
                timeline_words=len(pcm),complete_native_words=int(mask.sum()),zero_gap_samples=int((~mask).sum())*640,
                speech_parameters={k:record[k] for k in ("gain","station_gain","station_peak","harmonic_peak","harmonic_words","station_source_sha256","bundled_sha256") if k in record}))
        np.testing.assert_array_equal(np.array(accounted,dtype=np.int64),coords)
        info[role]=dict(profile=lane["profile"],files=full,total_received_words=len(coords),sample_rate=32000)
    return info


def excerpt(output,doc,audio,coords,values,added):
    tablepath=ROOT/"examples/dec01/direct-acoustics/korean-readback/mode-survey/survey.py"
    sys.path.insert(0,str(tablepath.parent))
    spec=spec_from_file_location("march_real_mode",tablepath);header=module_from_spec(spec);spec.loader.exec_module(header)
    tab=header.stock_signalling_table()
    groups=np.split(np.asarray(added,dtype=np.int64),np.flatnonzero(np.diff(added)!=1)+1)
    focus=max(groups,key=lambda g:(len(g),-g[0]))
    indices=np.searchsorted(coords,focus)
    np.testing.assert_array_equal(focus,coords[indices])
    modes=Counter(header.decode_header(int(w[0]),tab)[1] for w in values[indices])
    role="music" if modes["HQ"]+modes["TCX20"]>len(focus)/2 else "speech"
    row,=[r for r in audio[role]["files"] if r["first_native_word"]<=focus[0] and r["first_native_word"]+r["timeline_words"]>focus[-1]]
    first=max(row["first_native_word"],min(int((focus[0]+focus[-1]+1)//2)-300,
        row["first_native_word"]+row["timeline_words"]-600))
    with sf.SoundFile(output/row["file"]) as f:
        f.seek(640*(first-row["first_native_word"]))
        pcm=f.read(600*640,dtype="int16")
    assert len(pcm)==600*640
    direct=np.isin(np.arange(first,first+600),coords)
    assert not pcm.reshape(600,640)[~direct].any()
    path=HERE/("daegu-restored-"+role+"-12s.flac")
    sf.write(path,pcm,32000,subtype="PCM_16")
    decoded,rate=sf.read(path,dtype="int16")
    assert rate==32000 and np.array_equal(decoded,pcm)
    return dict(file=path.name,role=role,first_native_word=first,words=600,received_words=int(direct.sum()),
        first_seconds_from_timeline=(first-int(coords[0]))/50,
        restored_runs=[dict(first_native_word=int(g[0]),seconds_from_timeline=(int(g[0])-int(coords[0]))/50,
                            words=len(g)) for g in groups],
        added_words_in_clip=int(np.isin(added,np.arange(first,first+600)).sum()),zero_gap_samples=int((~direct).sum())*640,
        focal_longest_run_first=int(focus[0]),focal_words=len(focus),focal_evs_core_counts=dict(modes),
        restored_peak=max(abs(int(pcm.reshape(600,640)[focus-first].min())),abs(int(pcm.reshape(600,640)[focus-first].max()))),
        flac_sha256=sha(path),signed_pcm_sha256=pcm_hash(pcm))


if __name__=="__main__":
    # The private RAM stage can outlive its console if the executor reconnects.
    # Keep the traceback where the replay operator can diagnose and retry it.
    import traceback
    def preserve_error(kind, error, stack):
        trace = "".join(traceback.format_exception(kind, error, stack))
        (FIELD/"narrow-runtime/march-clock-verification-error.log").write_text(trace)
        sys.__excepthook__(kind,error,stack)
    sys.excepthook = preserve_error
    stage=Path(sys.argv[1])
    assert sha(HERE/"protocol.md")==PROTOCOL
    flight=read(stage/"flight.json")
    assert flight["commit"]==COMMIT and flight["manifest"]==SEAL and flight["input_sha256"]==SOURCE_SHA
    output=stage/"out";radio=output/"radio";doc=read(output/"report.json");reception=read(radio/"report.json")
    assert doc["iq_sha256"]==sha(stage/"input.wav")==SOURCE_SHA and doc["consumed_sample_pairs"]==10921472
    assert doc["sample_rate_hz"]==12000 and doc["receiver_report_sha256"]==sha(radio/"report.json")
    assert doc["verified_audio_words"]==0 and not doc["verified_audio_files"] and kcbs_identity(doc["services"])
    prior=read(CLOCK/"native-transfer/results.json")
    arms=signed_arms(stage,radio,reception,prior)
    result=checked_radio(radio,reception)
    coords,words=observed(radio/"diversity/transport/direct-slots.npz")
    media=audio_info(output,doc,coords)
    added=result["old"]["strongest_prior_fade_and_narrow_lines"]["new_22octet_words"]
    clip=excerpt(output,doc,media,coords,words,added)
    print("All physical receipt, strict text and WAV timeline checks passed.",flush=True)
    from audio_reference import verify_audio
    independent=verify_audio(stage,doc)
    final=dict(protocol_sha256=PROTOCOL,verifier_sha256=sha(Path(__file__)),release=flight,input_sample_pairs=doc["consumed_sample_pairs"],
        input_rate_hz=doc["sample_rate_hz"],elapsed_input_seconds=doc["consumed_sample_pairs"]/doc["sample_rate_hz"],
        receiver_status=doc["receiver_status"],services=doc["services"],delivery_report=sha(output/"report.json"),
        native_report=sha(radio/"report.json"),final_stage_regular_file_bytes=sum(p.stat().st_size for p in stage.rglob("*") if p.is_file()),
        radio=result,clock=arms,audio=media,excerpt=clip,independent_audio=independent)
    (HERE/"results.json").write_text(json.dumps(final,indent=2,allow_nan=False)+"\n")
    print("Saved full March receipt.",flush=True)
