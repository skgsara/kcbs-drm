"""Verify fixed forward and reverse clock corrections against the Daegu native union."""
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
from direct_kcbs_text import kcbs_identity
from inspect_drm_signalling import inspect_file

PIN="0cc921a1d131a69b6a52143de37009e7d7270deee1f403047171f8e186b71e44"
TRANSFER="51045ff3e2bd39466f7c103444efab6cb5d25aff809d3e7cf6167f48756ee8f2"
NAME="hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav"
ROOT=n.BASE/"fade-recovery/narrow-lines/transfer"/Path(NAME).stem
BASELINE=ROOT/"comprehensive-filter-union/transport"


def check_direct(path):
    with np.load(BASELINE/"direct-slots.npz",allow_pickle=False) as base, np.load(path/"direct-slots.npz",allow_pickle=False) as final:
        ix=np.searchsorted(final["ticks"],base["ticks"])
        np.testing.assert_array_equal(final["ticks"][ix],base["ticks"])
        mask=base["direct_octet_mask"]
        new=final["direct_octet_mask"]
        assert not (mask&~new[ix]).any()
        np.testing.assert_array_equal(base["direct_octets"][mask],final["direct_octets"][ix][mask])
        before=set((base["ticks"][:,None]*20+np.arange(20))[mask.sum(2)==22].tolist())
        after=set((final["ticks"][:,None]*20+np.arange(20))[new.sum(2)==22].tolist())
        assert before<=after
        return dict(earlier_octets=int(mask.sum()),added_octets=int(new.sum()-mask.sum()),added_words=sorted(after-before))


def arm(args):
    label,ppm,parent,centered,dream,wires=args
    path=parent/label
    path.mkdir()
    samples,fs=sf.read(centered,dtype="int16")
    corrected,ratio,clipped=n.correction(samples,ppm)
    iq=path/"fixed.wav"
    sf.write(iq,corrected,fs,subtype="PCM_16")
    length=len(corrected)
    del corrected,samples
    new_wires=[]
    profiles={}
    for name,iterations in (("wiener",1),("linear-time",2)):
        trace,measure=n.arm(iq,path/name,dream,name,iterations)
        print(label,name,measure["crc_valid_packets"],flush=True)
        new_wires.append(trace)
        profiles[name]=measure
    cache={}
    old=n.checked_snapshot(BASELINE,cache)
    result=n.new_snapshot(path/"union",wires+new_wires,old,cache)
    base=n.stats(BASELINE,old)
    expected=n.read(ROOT/"verified.json")["comprehensive"]["combined"]
    assert base==expected
    new=n.checked_snapshot(path/"union/transport",cache)
    packets=[]
    units=sorted(new.units.keys()-old.units.keys())
    for t,q in sorted(new.packets.keys()-old.packets.keys()):
        donors=[p.parent.parent.name for p in new_wires if str(p) in new.witnesses[t,q]]
        assert donors
        packets.append(dict(tick=t,ordinal=q,sha256=sha256(new.packets[t,q]).hexdigest(),profiles=donors))
    contributors={k for row in packets if row["tick"] in units for k in row["profiles"]}
    output=dict(applied_ppm=ppm,ratio=[ratio.numerator,ratio.denominator],corrected_frames=length,
                clipped_components=clipped,corrected_sha256=n.sha(iq),baseline=base,combined=result,profiles=profiles,
                added_packets=packets,added_units=units,added_groups=sorted(new.groups.keys()-old.groups.keys()),
                direct=check_direct(path/"union/transport"))
    print(label,"union",len(packets),len(units),len(output["direct"]["added_words"]),flush=True)
    for name,iterations in (("wiener",1),("linear-time",2)):
        if name in contributors:
            _,other=n.arm(iq,path/(name+"-repeat"),dream,name,iterations)
            assert profiles[name]==other
            profiles[name]["repeat_identical"]=True
    return label,output


def run(temp):
    registry=HERE.parent/"transfer/results.json"
    assert n.sha(registry)==TRANSFER and n.sha(HERE/"protocol.md")==PIN
    source=n.ROOT/"recordings"/NAME
    ppm=n.read(registry)["qualified_early_guard_ppm"][NAME]
    assert ppm==74.81060606060606
    survey=n.read(ROOT/"survey.json")
    assert n.sha(source)==survey["sha256"]
    staged=temp/"nominal.wav"
    clipped_base=n.derotate(source,staged,survey["subtracted_hz"])
    assert n.sha(staged)==survey["centered_sha256"]==n.sha(ROOT/"centered.wav")
    wrappers=n.read(ROOT/"result.json")["baseline_profiles"]
    nominal=n.read(ROOT/"comprehensive/report.json")
    initial=[]
    for r in nominal["diversity"]["fade_recovery"]["passes"]:
        wire=n.confirmed(ROOT/"comprehensive"/r["directory"])
        record=next(x for x in wrappers if x["profile"]==r["profile"])
        assert record["msc_sha256"]==n.sha(wire)
        initial.append(dict(profile=r["profile"],msc_sha256=n.sha(wire),fac_sha256=n.sha(wire.with_name("signalling.bits"))))
    wires=sorted({Path(s) for pairs in n.read(BASELINE/"provenance.json").values() for s,i in pairs})
    assert all(kcbs_identity(inspect_file(p.with_name("signalling.bits"))["fac_services"]) for p in wires)
    dream=Path(nominal["dream"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        arms=dict(pool.map(arm,[(label,r,temp,staged,dream,wires) for label,r in (("predicted",ppm),("opposite",-ppm))]))
    def keys(label):
        return {(row["tick"],row["ordinal"]):row["sha256"] for row in arms[label]["added_packets"]}
    a,b=keys("predicted"),keys("opposite")
    shared=sorted(a.keys()&b.keys())
    assert all(a[k]==b[k] for k in shared)
    return dict(protocol=PIN,precommitted_rf_transfer=TRANSFER,scorer=n.sha(Path(__file__)),frontend_scorer=n.sha(Path(n.__file__)),
                nominal_iq_sha256=n.sha(source),nominal_centered_sha256=n.sha(staged),nominal_centering_clipped=clipped_base,
                dream_sha256=n.sha(dream),nominal=initial,study=n.sha(ROOT/"verified.json"),arms=arms,
                common_new_packet_coordinates=shared,more_completed_units_in_predicted=len(arms["predicted"]["added_units"])>len(arms["opposite"]["added_units"]))


if __name__=="__main__":
    with TemporaryDirectory(prefix="kcbs-kl-transfer-",dir="/dev/shm") as scratch:
        result=run(Path(scratch))
        n.save(HERE/"results.json",result)
