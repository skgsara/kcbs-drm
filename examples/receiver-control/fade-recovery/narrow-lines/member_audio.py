"""Render the completed historical member group using its full contiguous native run."""
from collections import Counter
import csv
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from survey import DEST,HERE,read,save,sha
from run import BASE,ROOT
from estimate_kcbs_speech import observed
from listen_kcbs_iq import MUSIC,playback_module


def transform_groups(native,header,table):
    """Independently classify each complete, actually received 60-word group."""
    groups=native.with_name("groups.npz")
    with np.load(groups,allow_pickle=False) as archive:
        counters=archive["counters"].astype(np.int64)
    if np.any(np.diff(counters)<=0):
        raise ValueError("Group counters must be unique and sorted")
    with np.load(native,allow_pickle=False) as archive:
        ticks=archive["ticks"]
        expected=3*counters[:,None]+np.arange(3)
        i=np.searchsorted(ticks,expected)
        np.testing.assert_array_equal(ticks[i],expected)
        mask=archive["direct_octet_mask"][i].reshape(-1,60,33)
        transmitted=np.arange(33)%3!=1
        if not (mask==transmitted).all():
            raise ValueError("Unexpected received octet mask in a complete group")
        words=archive["direct_octets"][i].reshape(-1,60,33)
    modes={int(m):header.decode_header(int(m),table)[1] for m in np.unique(words[:,:,0])}
    records={}
    for counter,group in zip(counters,words,strict=True):
        types=Counter(modes[int(x)] for x in group[:,0])
        if set(types)<={"TCX20","HQ"}:
            digest=sha256(group[:,transmitted].tobytes()).hexdigest()
            records[int(counter)]=(types["TCX20"],types["HQ"],digest)
    return records


def verify_ledger(past,native,added,header,table,source_hash):
    directory=HERE.parent
    ledger=directory/"member-transform-groups.csv"
    meta=read(directory/"member-groups.json")
    if (sha(ledger)!=meta["csv_sha256"] or source_hash!=meta["iq_sha256"]
            or sha(past)!=meta["projection_sha256"]
            or sha(past.with_name("groups.npz"))!=meta["complete_group_archive_sha256"]):
        raise ValueError("Prior member ledger, baseline transport or source IQ differs")
    records={}
    with ledger.open(newline="") as f:
        for row in csv.DictReader(f):
            c=int(row["counter"])
            if c in records or int(row["first_native_word"])!=60*c:
                raise ValueError("Duplicate counter or inconsistent ledger position")
            records[c]=(int(row["tcx20_words"]),int(row["hq_words"]),row["observed_octets_sha256"])
    before=transform_groups(past,header,table)
    after=transform_groups(native,header,table)
    if len(records)!=meta["transform_only"] or records!=before:
        raise ValueError("Centered baseline differs from prior ledger")
    additional=after.keys()-records.keys()
    if additional!={added} or any(after.get(k)!=v for k,v in records.items()):
        raise ValueError("New group attribution or old received octets disagree")
    classes=Counter("all_hq" if not t else "all_tcx20" if not h else "mixed_tcx20_hq"
                    for t,h,_ in after.values())
    return dict(prior_ledger_sha256=sha(ledger),prior_transform_only_groups=len(records),
                added_transform_counters=sorted(additional),complete_transform_only_groups=len(after),
                complete_transform_classes=classes)


def main():
    receiver = BASE/"programme-listening/member-centered"
    old = read(receiver/"report.json")
    trial = read(DEST/"member-centered/receipt.json")
    native = DEST/"member-centered/combined/transport/direct-slots.npz"
    if sha(native)!=trial["combined"]["hashes"]["direct-slots.npz"]:
        raise ValueError("Different native packet projection")
    counter, = trial["combined"]["retention"]["added_group_counters"]
    first=60*counter
    coords,words=observed(native)
    select=np.searchsorted(coords,first+np.arange(60))
    np.testing.assert_array_equal(coords[select],first+np.arange(60))
    tablefile=ROOT/"examples/dec01/direct-acoustics/korean-readback/mode-survey/survey.py"
    sys.path.insert(0,str(tablefile.parent))
    spec=spec_from_file_location("header_survey",tablefile)
    header=module_from_spec(spec)
    spec.loader.exec_module(header)
    table=header.stock_signalling_table()
    counts=Counter(header.decode_header(int(x),table)[1] for x in words[select,0])
    raw=words[select][:,np.arange(33)%3!=1].tobytes()
    past = receiver/"radio/diversity/transport/direct-slots.npz"
    ledger=verify_ledger(past,native,counter,header,table,old["iq_sha256"])
    previous, _ = observed(past)
    missing=np.flatnonzero(~np.isin(coords[select],previous))
    if len(missing)!=7 or set(counts)!={"TCX20","HQ"}:
        raise ValueError("Unexpected group coverage or class")
    left=select[0]
    while left and coords[left]-coords[left-1]==1:
        left-=1
    end=select[-1]+1
    while end<len(coords) and coords[end]-coords[end-1]==1:
        end+=1
    module=playback_module("audition_half_hop",MUSIC/"half-hop/half_hop_runtime.py")
    signed=np.concatenate(list(module.synthesize(words[left:end],coords[left:end],module.load_models())))
    lo=select[0]-left
    section=signed[lo:lo+60]
    current=BASE/"broadcast-prosody/updated-member-centered"
    info,=read(current/"full-report.json")["files"]
    start=first-(20*info["first_native_tick"]+info["first_slot"])
    with sf.SoundFile(current/info["file"]) as wav:
        wav.seek(640*start)
        baseline=wav.read(60*640,dtype="int16").reshape(60,640)
    if baseline[missing].any() or not np.all(section[missing].any(axis=1)):
        raise ValueError("Previous gap or new played samples disagree")
    file=HERE/"member-43908550.flac"
    sf.write(file,section.ravel(),32000,subtype="PCM_16")
    y,rate=sf.read(file,dtype="int16")
    np.testing.assert_array_equal(y,section.ravel())
    if rate!=32000: raise ValueError("Expected original PCM rate")
    save(HERE/"member-audio.json",dict(iq_sha256=old["iq_sha256"],native=sha(native),group_counter=int(counter),
         original_covered_words=int(len(select)-len(missing)),received_words=len(select),new_positions=missing.tolist(),first_word=int(first),
         **ledger,mode_counts=counts,direct_octets=len(raw),direct_octets_sha256=sha256(raw).hexdigest(),
         render_first_word=int(coords[left]),render_full_contiguous_words=int(end-left),audition=file.name,
         signed_pcm_sha256=sha256(y.astype("<i2").tobytes()).hexdigest(),flac_sha256=sha(file),
         restored_samples=int(len(missing)*640),verification=sha(Path(__file__))))


if __name__=="__main__":
    main()
