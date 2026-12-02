"""Check the one preselected opposite clock sign against the member's native baseline."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"wide"))
import native as n

PIN="a1295c507830e69a7474b2eeaabc952b6e8f69a765fd0757caa6aa8b654d328b"


def go(folder):
    assert n.sha(HERE/"protocol.md")==PIN
    first=HERE.parent/"wide/native.json"
    forecast=n.read(first)
    radio=n.BASE/"narrow-runtime/member/radio"
    doc=n.read(radio/"report.json")
    source=Path(doc["source"])
    assert n.sha(source)==forecast["iq_sha256"]
    channel,centered,corrected=(folder/k for k in ("channel.wav","centered.wav","opposite.wav"))
    n.extract(source,channel,0.)
    n.derotate(channel,centered,doc["diversity"]["fade_recovery"]["subtracted_carrier_offset_hz"])
    assert n.sha(centered)==forecast["centered_sha256"]
    sig,fs=sf.read(centered,dtype="int16")
    ppm=-forecast["applied_ppm"]
    assert ppm==13.257575757575758
    out,ratio,clips=n.correction(sig,ppm)
    sf.write(corrected,out,fs,subtype="PCM_16")
    count=len(out)
    del sig,out
    profiles=(("wiener",1),("linear-time",2))
    def run(profile):
        k,it=profile
        return n.arm(corrected,folder/k,Path(doc["dream"]),k,it)
    with ThreadPoolExecutor(max_workers=2) as pool:
        measures=list(pool.map(run,profiles))
    before=radio/"diversity/transport"
    previous_files=sorted({Path(p) for pairs in n.read(before/"provenance.json").values() for p,i in pairs})
    assert all(n.kcbs_identity(n.inspect_file(f.with_name("signalling.bits"))["fac_services"]) for f in previous_files)
    cache={}
    old=n.checked_snapshot(before,cache)
    assert n.stats(before,old)==forecast["baseline"]
    summary=n.new_snapshot(folder/"union",previous_files+[p for p,r in measures],old,cache)
    after=folder/"union/transport"
    now=n.checked_snapshot(after,cache)
    units=sorted(now.units.keys()-old.units.keys())
    groups=sorted(now.groups.keys()-old.groups.keys())
    previous={(r["tick"],r["ordinal"]):r["payload_sha256"] for r in forecast["new_packets"]}
    newrows=[]
    for t,q in sorted(now.packets.keys()-old.packets.keys()):
        digest=sha256(now.packets[t,q]).hexdigest()
        witnesses=[r["profile"] for p,r in measures if str(p) in now.witnesses[t,q]]
        assert witnesses and previous.get((t,q),digest)==digest
        newrows.append(dict(tick=t,ordinal=q,sha256=digest,profiles=witnesses))
    with np.load(before/"direct-slots.npz",allow_pickle=False) as a,np.load(after/"direct-slots.npz",allow_pickle=False) as b:
        ix=np.searchsorted(b["ticks"],a["ticks"])
        np.testing.assert_array_equal(b["ticks"][ix],a["ticks"])
        oldmask=a["direct_octet_mask"]; newmask=b["direct_octet_mask"]
        assert not (oldmask&~newmask[ix]).any()
        np.testing.assert_array_equal(a["direct_octets"][oldmask],b["direct_octets"][ix][oldmask])
        x=set((a["ticks"][:,None]*20+np.arange(20))[oldmask.sum(axis=2)==22].tolist())
        y=set((b["ticks"][:,None]*20+np.arange(20))[newmask.sum(axis=2)==22].tolist())
        assert x<=y
        words=sorted(y-x)
    shared=sorted(previous.keys()&{(r["tick"],r["ordinal"]) for r in newrows})
    print("Opposite adds",len(newrows),len(units),len(groups),len(words),"Shared",len(shared),flush=True)
    profiles_by_name={r["profile"]:r for p,r in measures}
    needed={p for row in newrows if row["tick"] in units for p in row["profiles"]}
    for name,it in profiles:
        if name in needed:
            _,repeat=n.arm(corrected,folder/(name+"-repeat"),Path(doc["dream"]),name,it)
            assert repeat==profiles_by_name[name]
            profiles_by_name[name]["repeat_identical"]=True
    return dict(protocol=PIN,code=n.sha(Path(__file__)),positive_native_receipt=n.sha(first),applied_ppm=ppm,
                original_iq_sha256=n.sha(source),nominal_centered_sha256=n.sha(centered),corrected_sha256=n.sha(corrected),
                output_frames=count,clipped_components=clips,ratio=[ratio.numerator,ratio.denominator],profiles=profiles_by_name,
                baseline=forecast["baseline"],combined=summary,new_packets=newrows,new_units=units,new_groups=groups,
                new_22octet_words=words,shared_new_packets=shared,
                shared_new_words=sorted(set(words)&set(forecast["new_22octet_words"])),includes_counter_43908104=43908104 in groups)


if __name__=="__main__":
    with TemporaryDirectory(prefix="kcbs-member-opposite-",dir="/dev/shm") as work:
        n.save(HERE/"results.json",go(Path(work)))
