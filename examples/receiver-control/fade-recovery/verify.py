"""Verify archived baselines, fresh listening deliveries, wire evidence and all playback slots."""
from pathlib import Path
import json
import sys

import numpy as np
import soundfile as sf

from run import ROOT, BASE, HERE, WORK, PINS, read, save, sha, stats, checked_snapshot, compare


def original_labels(name):
    return BASE/"programme-listening"/("expanded/edogawa" if name=="edogawa" else "original-"+name)


def check_playback(out,x,direct):
    result={}
    for key in ("music","speech"):
        coordinates=[]
        waves=[]
        for row in x[key]["files"]:
            pcm=out/row["file"]
            if sha(pcm)!=row["sha256"]:
                raise ValueError("published PCM bytes differ")
            start=row["first_native_tick"]*20+row["first_slot"]
            wave,rate=sf.read(pcm,dtype="int16")
            hop=rate//50
            if rate%50 or wave.ndim!=1 or len(wave)%hop:
                raise ValueError("unexpected WAV grid")
            n=len(wave)//hop
            if n!=row.get("timeline_slots",n) or len(wave)!=row.get("samples",len(wave)):
                raise ValueError("declared receiver WAV length differs")
            m=np.zeros(n,bool)
            for k,count in row["received_ranges"]:
                if k<0 or count<=0 or k+count>n or m[k:k+count].any():
                    raise ValueError("overlapping or invalid received WAV ranges")
                m[k:k+count]=True
            if np.any(wave.reshape(n,-1)[~m]):
                raise ValueError("unreceived audio must be silent")
            coordinates.extend((start+np.flatnonzero(m)).tolist())
            waves.append(dict(name=row["file"],sha256=row["sha256"],sample_rate=rate,
                              samples=len(wave),received_samples=int(m.sum())*(rate//50),
                              gap_samples=int((~m).sum())*(rate//50)))
        equality=np.array_equal(np.asarray(coordinates,dtype=np.int64),direct)
        if not equality:raise ValueError("WAV slot coverage differs from received octets")
        result[key]=waves
    return result


def checks(name, delivery=None):
    pin,old=PINS[name]
    saved=original_labels(name)
    old_out=read(saved/"report.json")
    nominal=WORK/"nominal"/name
    final=delivery or WORK/"delivered"/name
    x=read(final/"report.json")
    nominal_report=read(nominal/"report.json")
    native=read(final/x["receiver_report"])
    rn=read(nominal/nominal_report["receiver_report"])
    if x["iq_sha256"]!=pin or nominal_report["iq_sha256"]!=pin or x["verified_audio_words"] or \
        x["verified_audio_files"] or sha(final/x["receiver_report"])!=x["receiver_report_sha256"]:
        raise ValueError("changed input, verified audio or native report")
    for directory in (final/"radio/transport",final/"radio/diversity/transport"):
        certificate=read(directory/"assembled-text.json")
        if certificate["provenance_sha256"]!=sha(directory/"provenance.json") or certificate["packets_sha256"]!=sha(directory/"packets.npz"):
            raise ValueError("literal text certificate does not bind the final evidence")
    manifests=[final/"radio/rf/manifest.json",*(final/"radio").glob("diversity/*/rf/manifest.json")]
    for manifest in manifests:
        record=read(manifest)
        if ".programme-listening-" in record["source"]:
            recipe=record["temporary_source"]
            if recipe["original_iq"]!=native["source"] or recipe["retained"] or                 ("channel_metadata" in recipe and not (final/"radio"/recipe["channel_metadata"]).is_file()):
                raise ValueError("temporary input not tied to retained IQ")
    primary=native["diversity"]
    recovery=primary["fade_recovery"]
    if recovery["status"]!="combined" or len(recovery["passes"])!=2 or "fade_recovery" in rn["diversity"]:
        raise ValueError("incorrect reception policy")
    paths=[old/"diversity/transport",nominal/"radio/diversity/transport",final/"radio/diversity/transport"]
    research=read(WORK/"repeat"/name/"result.json")
    previous=read(WORK/("first" if name=="edogawa" else "confirmation")/name/"result.json")
    const=research["arms"]["constant"]
    if const!=previous["arms"]["constant"]:
        raise ValueError("research constant correction failed to reproduce across original IQ runs")
    # Check stable numerical/native identifiers rather than absolute staging paths.
    if recovery["tracking"]!=research["survey"] or recovery["centered_iq_sha256"]!=const["iq_sha256"]:
        raise ValueError("production IQ correction differs from independent research implementation")
    for observed,expected in zip(recovery["passes"],const["native"],strict=True):
        p=final/"radio"/observed["directory"]/"rf"
        if (not observed["identity_accepted"] or observed["profile"]!=expected["profile"]
                or sha(p/"msc.bin")!=expected["msc_sha256"] or sha(p/"signalling.bits")!=expected["signalling_sha256"]):
            raise ValueError("native correction traces or identity differ")
    cache={}
    a=checked_snapshot(paths[0],cache)
    b=checked_snapshot(paths[2],cache)
    retained=compare(a,b)
    support={}
    for coord in b.packets.keys()-a.packets.keys():
        labels=tuple(sorted({Path(path).parents[1].name for path in b.witnesses[coord]}))
        if any(not label.startswith("fade-") for label in labels):
            raise ValueError("new cell attributed to unchanged baseline")
        key=" and ".join(labels)
        support[key]=support.get(key,0)+1
    before,after=stats(paths[0],a),stats(paths[2],b)
    for item,expected in before["hashes"].items():
        if sha(paths[1]/item)!=expected:
            raise ValueError("ordinary reacquisition native data changed")
    if after["hashes"]!=const["combined"]["hashes"]:
        raise ValueError("ordinary fade option differs from study")
    for k in ("music","speech"):
        if [r["sha256"] for r in nominal_report[k]["files"]]!=[r["sha256"] for r in old_out[k]["files"]]:
            raise ValueError("legacy listening profile changed")
    with np.load(paths[2]/"direct-slots.npz",allow_pickle=False) as z:
        r,s=np.nonzero(z["direct_octet_mask"].sum(axis=2)==22)
        coords=z["ticks"][r]*20+s
        with np.load(paths[0]/"direct-slots.npz",allow_pickle=False) as z0:
            ix=np.searchsorted(z["ticks"],z0["ticks"])
            np.testing.assert_array_equal(z["ticks"][ix],z0["ticks"])
            m=z0["direct_octet_mask"]
            if not np.all(z["direct_octet_mask"][ix][m]):
                raise ValueError("lost direct octets")
            np.testing.assert_array_equal(z["direct_octets"][ix][m],z0["direct_octets"][m])
    playback=check_playback(final,x,coords)
    if native["consumed_sample_pairs"]!=rn["consumed_sample_pairs"] or native["services"]!=rn["services"]:
        raise ValueError("service or consumed source extent changed")
    for p in ("rf/msc.bin","rf/signalling.bits","transport/packets.npz","transport/data_units.npz","transport/groups.npz","transport/direct-slots.npz"):
        if sha(final/"radio"/p)!=sha(old/p) or sha(nominal/"radio"/p)!=sha(old/p):
            raise ValueError("primary default receiver changed")
    acoustic={}
    for label,section,key in (("acoustic_field_rows","direct_acoustics","slots_with_fields"),
                              ("direct_highband_parameter_rows","direct_acoustics","slots_with_direct_shb_parameters"),
                              ("estimated_tcx_level_rows","estimated_tcx_music_level","estimated_slots")):
        before_count=rn["diversity"][section][key]
        after_count=primary[section][key]
        acoustic[label]=dict(before=before_count,after=after_count,additional=after_count-before_count)
    return dict(iq_sha256=pin,source=Path(native["source"]).name,original_samples=native["consumed_sample_pairs"],sample_rate=native["sample_rate_hz"],
                service=native["services"],pilot_tracking=recovery["tracking"],subtracted_offset_hz=recovery["subtracted_carrier_offset_hz"],
                centered_sha256=recovery["centered_iq_sha256"],native_correction_passes=const["native"],
                baseline=before,expanded=after,retention=retained,new_packet_profile_support=support,legacy_waveform_sha256={
                    k:[r["sha256"] for r in nominal_report[k]["files"]] for k in ("music","speech")},
                listening=playback,acoustic_counts=acoustic,verified_complete_audio_words=x["verified_audio_words"],
                verified_text_records=primary["assembled_text"]["records"],source_and_projection_preserved=True)


if __name__=="__main__":
    results={name:checks(name) for name in PINS}
    save(HERE/"integrated.json",dict(protocol_sha256=sha(HERE/"protocol.md"),
                                    selection_protocol_sha256=sha(HERE/"rotation-controls.md"),sources=results))
