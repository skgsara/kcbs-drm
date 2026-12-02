"""Check complete new listening deliveries against independently reconstructed native packets."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from run import BASE, ROOT, checked_snapshot, compare, read, save, sha, stats

WORK=BASE/"narrow-runtime"
RESEARCH=BASE/"fade-recovery/narrow-lines"
TRANSFER=RESEARCH/"transfer/2026-11-27T12_09_09Z_3205.00_iq"
ORIGINAL=BASE/"broadcast-prosody"
CASES={
    "new-transfer": (TRANSFER/"comprehensive/diversity/transport",TRANSFER/"comprehensive-filter-union/transport",4478),
    "original-3205": (ORIGINAL/"current-3205/radio/diversity/transport",RESEARCH/"3205/combined/transport",8376),
    "original-6140": (ORIGINAL/"current-6140/radio/diversity/transport",ORIGINAL/"current-6140/radio/diversity/transport",9512)}


def verify(name,baseline,expected,total):
    out=WORK/name
    doc=read(out/"report.json")
    rx=read(out/"radio/report.json")
    assert doc["iq_sha256"]==sha(Path(rx["source"])) and doc["verified_audio_words"]==0 and not doc["verified_audio_files"]
    assert sha(out/"radio/report.json")==doc["receiver_report_sha256"]
    narrow=rx["diversity"]["fade_recovery"]["narrow_lines"]
    directory=out/"radio/diversity/transport"
    cache={}
    old,new=(checked_snapshot(p,cache) for p in (baseline,directory))
    delta=compare(old,new)
    for data in ("groups.npz","data_units.npz","packets.npz","direct-slots.npz"):
        with np.load(directory/data,allow_pickle=False) as observed,np.load(expected/data,allow_pickle=False) as independently:
            assert set(observed.files)==set(independently.files)
            for key in independently:
                np.testing.assert_array_equal(observed[key],independently[key])
    complete=stats(directory,new)
    assert complete["all_direct_words"]==total
    paths=[p for rows in read(directory/"provenance.json").values() for p,_ in rows]
    assert all(Path(p).is_relative_to(out/"radio") and Path(p).is_file() for p in set(paths))
    for p in narrow["passes"]:
        item=read(out/"radio"/p["directory"]/"rf/manifest.json")["temporary_source"]
        assert item["sha256"]==narrow["filtered_sha256"] and item["original_iq"]==rx["source"]
    record=dict(input=doc["iq_sha256"],samples=doc["consumed_sample_pairs"],rate=doc["sample_rate_hz"],
        receiver=doc["receiver_status"],verified_complete_evs_words=doc["verified_audio_words"],narrow=narrow,
        baseline=stats(baseline,old),reception=complete,delta=delta,retained_native_wire_files=len(set(paths)),wav={})
    for role in ("speech","music"):
        item,=doc[role]["files"]
        wave,rate=sf.read(out/item["file"],dtype="int16")
        assert rate==32000 and sha(out/item["file"])==item["sha256"] and len(wave)%640==0
        mask=np.zeros(len(wave)//640,dtype=bool)
        for start,length in item["received_ranges"]:
            mask[start:start+length]=True
        words=wave.reshape(-1,640)
        assert mask.sum()==total and not words[~mask].any() and np.abs(wave.astype("i4")).max()<32767
        record["wav"][role]=dict(sha256=item["sha256"],samples=len(wave),received_words=total,received_ranges=len(item["received_ranges"]),
              absent_samples=int((~mask).sum())*640,profile=doc[role]["profile"])
        if name=="new-transfer":
            first=item["first_native_tick"]*20+item["first_slot"]
            group=43872481
            start=group*60-first
            if role=="music":
                excerpt=HERE/"nov27-120909-group-43872481.flac"
                assert mask[start:start+60].all()
                y=words[start:start+60].ravel()
                sf.write(excerpt,y,rate,subtype="PCM_16")
                z,sr=sf.read(excerpt,dtype="int16")
                np.testing.assert_array_equal(z,y)
                assert sr==rate
                record["audition"]=dict(group=group,role=role,hash=sha(excerpt),first_word=first+start,
                                      sample_start=start*640,samples=len(y),seconds=len(y)/rate)
        elif name=="original-6140":
            assert sha(out/item["file"])==sha(ORIGINAL/"current-6140"/item["file"])
    return record


if __name__=="__main__":
    results={name:verify(name,*paths) for name,paths in CASES.items()}
    clean=read(WORK/"isolated.json")
    assert clean["input"]==results["new-transfer"]["input"]
    assert all(clean["output_sha256"][k]==v["sha256"] for k,v in results["new-transfer"]["wav"].items())
    save(HERE/"clean.json",clean)
    save(HERE/"replays.json",dict(code=sha(Path(__file__)),isolation=sha(HERE/"clean.json"),cases=results))
