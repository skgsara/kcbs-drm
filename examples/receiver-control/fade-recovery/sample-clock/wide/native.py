"""Replay one fixed, observed sample clock and recheck all retained native CRC evidence."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from run import ROOT,BASE,read,sha,save,native_pass,extract,confirmed,new_snapshot,checked_snapshot,stats
from track_drm_pilots import derotate
from direct_kcbs_text import kcbs_identity
from inspect_drm_signalling import inspect_file
PIN="c4260e44f39cbca077b999afa216f7e6fd9a2e5366f5d44f202d6d2aef02e329"


def correction(samples,ppm):
    ratio=Fraction(1+ppm/1e6).limit_denominator(100000)
    output=resample_poly(samples.astype(np.float64),ratio.numerator,ratio.denominator,axis=0)
    counts=np.rint(output)
    clipped=int(np.count_nonzero((counts < -32768) | (counts > 32767)))
    return np.clip(counts,-32768,32767).astype(np.int16),ratio,clipped


def arm(iq,where,dream,profile,it):
    where.mkdir()
    _,result=native_pass(iq,where,dream,profile,it)
    assert result["native_rows"] and kcbs_identity(result["services"])
    msc=confirmed(where)
    return msc,dict(profile=profile,iterations=it,rows=result["native_rows"],
                    crc_valid_packets=result["crc_valid_packets"],msc_sha256=sha(msc),
                    fac_sha256=sha(msc.with_name("signalling.bits")))


def run(temp):
    assert sha(HERE/"native-protocol.md")==PIN
    outcome=read(HERE/"results.json")["inputs"]
    assert [n for n,v in outcome.items() if v["result"]["qualified"]]==["member"]
    ppm=outcome["member"]["result"]["guard"]["early"]["ppm"]
    assert ppm==-13.257575757575758
    radio=BASE/"narrow-runtime/member/radio"
    report=read(radio/"report.json")
    source=Path(report["source"])
    assert sha(source)==outcome["member"]["iq_sha256"]
    previous=report["diversity"]["fade_recovery"]
    channel=temp/"channel.wav"
    extract(source,channel,0.)
    centered=temp/"centered.wav"
    derotate(channel,centered,previous["subtracted_carrier_offset_hz"])
    assert sha(centered)==previous["centered_iq_sha256"]
    with sf.SoundFile(centered) as f:
        samples=f.read(dtype="int16")
    null,_,clipped=correction(samples[:24000],0)
    assert not clipped and np.array_equal(null,samples[:24000])
    corrected,ratio,clipped=correction(samples,ppm)
    ninput=len(samples)
    del samples
    assert len(corrected)==(ninput*ratio.numerator+ratio.denominator-1)//ratio.denominator
    iq=temp/"rate.wav"
    sf.write(iq,corrected,12000,subtype="PCM_16")
    frames=len(corrected)
    del corrected
    profiles=(("wiener",1),("linear-time",2))
    dream=Path(report["dream"])
    newwire=[]
    summaries={}
    for profile,it in profiles:
        msc,measurement=arm(iq,temp/profile,dream,profile,it)
        newwire.append(msc)
        summaries[profile]=measurement
        print(profile,measurement,flush=True)
    before=radio/"diversity/transport"
    cache={}
    prior=checked_snapshot(before,cache)
    wires=sorted({Path(s) for witnesses in read(before/"provenance.json").values() for s,i in witnesses})
    assert all(kcbs_identity(inspect_file(p.with_name("signalling.bits"))["fac_services"]) for p in wires)
    union=new_snapshot(temp/"union",wires+newwire,prior,cache)
    now=checked_snapshot(temp/"union/transport",cache)
    extra=sorted(now.packets.keys()-prior.packets.keys())
    added_units=sorted(now.units.keys()-prior.units.keys())
    added_groups=sorted(now.groups.keys()-prior.groups.keys())
    novel=[]
    for t,q in extra:
        donors=[p.parent.parent.name for p in newwire if str(p) in now.witnesses[t,q]]
        assert donors
        novel.append(dict(tick=t,ordinal=q,profiles=donors,payload_sha256=sha256(now.packets[t,q]).hexdigest()))
    with np.load(before/"direct-slots.npz",allow_pickle=False) as a, np.load(temp/"union/transport/direct-slots.npz",allow_pickle=False) as b:
        ix=np.searchsorted(b["ticks"],a["ticks"])
        assert (ix<len(b["ticks"])).all() and np.array_equal(b["ticks"][ix],a["ticks"])
        mask=a["direct_octet_mask"]
        newmask=b["direct_octet_mask"]
        assert not (mask & ~newmask[ix]).any() and np.array_equal(a["direct_octets"][mask],b["direct_octets"][ix][mask])
        earlier=set((a["ticks"][:,None]*20+np.arange(20))[mask.sum(axis=2)==22].tolist())
        later=set((b["ticks"][:,None]*20+np.arange(20))[newmask.sum(axis=2)==22].tolist())
        assert earlier<=later
        extra_words=sorted(later-earlier)
        total_octets=int(newmask.sum()-mask.sum())
    contributing={p for row in novel if row["tick"] in added_units for p in row["profiles"]}
    for profile,it in profiles:
        if profile in contributing:
            _,again=arm(iq,temp/(profile+"-repeat"),dream,profile,it)
            assert summaries[profile]==again
            summaries[profile]["repeat_same_msc_and_fac"]=True
    return dict(protocol=PIN,scorer=sha(Path(__file__)),rate_study=sha(HERE/"results.json"),iq_sha256=sha(source),
                dream_sha256=sha(dream),applied_ppm=ppm,actual_ratio=[ratio.numerator,ratio.denominator],
                input_frames=ninput,output_frames=frames,treated_iq_sha256=sha(iq),centered_sha256=sha(centered),
                prior_centered_profiles=[dict(profile=r["profile"],msc_sha256=sha(confirmed(radio/r["directory"]))) for r in previous["passes"]],
                clipped=clipped,matched_null_samples=len(null)*2,new_profiles=summaries,
                baseline=stats(before,prior),combined=union,new_packets=novel,
                new_units=added_units,new_groups=added_groups,new_22octet_words=extra_words,new_direct_octets=total_octets)


if __name__=="__main__":
    with TemporaryDirectory(prefix="kcbs-clock-",dir="/dev/shm") as scratch:
        receipt=run(Path(scratch))
        save(HERE/"native.json",receipt)
        print(receipt["combined"]["retention"]["gains"],len(receipt["new_22octet_words"]),flush=True)
