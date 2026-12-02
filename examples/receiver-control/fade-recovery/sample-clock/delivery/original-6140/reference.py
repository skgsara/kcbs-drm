"""Render the entire independent music reference from both fixed-rate research arms."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
CLOCK = HERE.parents[1]
sys.path.insert(0,str(CLOCK / "guard-harmonics"))
import pilot_native as pilot
from native import ROOT
from estimate_kcbs_speech import observed

STUDY = ROOT / "examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin"
sys.path.insert(0,str(STUDY))
from anchor import render, runtime


def independent_transport(temp, record):
    radio = pilot.BASE / "narrow-runtime/original-6140/radio"
    rx = pilot.read(radio/"report.json")
    raw = Path(rx["source"])
    assert pilot.sha(raw)==record["source"]
    channel, centered = temp/"channel.wav", temp/"centered.wav"
    pilot.extract(raw,channel,0.)
    pilot.derotate(channel,centered,rx["diversity"]["fade_recovery"]["subtracted_carrier_offset_hz"])
    assert pilot.sha(centered)==record["centered"]
    original,rate = sf.read(centered,dtype="int16")
    candidates = {}
    with ThreadPoolExecutor(max_workers=2) as exe:
        for key in ("measured","opposite"):
            expected = record["arms"][key]
            result,ratio,clipped = pilot.correction(original,expected["ppm"])
            assert [ratio.numerator,ratio.denominator]==expected["ratio"] and clipped==expected["clipped"]
            path = temp/(key+".wav")
            sf.write(path,result,rate,subtype="PCM_16")
            assert pilot.sha(path)==expected["iq_sha256"]
            for profile,it in pilot.PROFILES:
                candidates[key,profile]=exe.submit(pilot.arm,path,temp/(key+"-"+profile),Path(rx["dream"]),profile,it)
    previous = radio/"diversity/transport"
    paths = sorted({Path(p) for pairs in pilot.read(previous/"provenance.json").values() for p,i in pairs})
    for (key,profile), future in candidates.items():
        wire, result = future.result()
        expected = record["arms"][key]["profiles"][profile]
        assert all(expected[k]==v for k,v in result.items())
        paths.append(wire)
    cache={}
    prior=pilot.checked_snapshot(previous,cache)
    combined=pilot.new_snapshot(temp/"both",paths,prior,cache)
    now=temp/"both/transport"
    direct=pilot.direct_changes(previous,now)
    assert combined["hashes"]==record["arms"]["measured"]["combined"]["hashes"]
    assert direct==record["arms"]["measured"]["direct"]
    return now,previous,combined,direct


def reference(now,previous,extra):
    coord,words=observed(now/"direct-slots.npz")
    previous_coord,_=observed(previous/"direct-slots.npz")
    assert np.array_equal(np.setdiff1d(coord,previous_coord),extra)
    runs=np.split(np.arange(len(coord)),np.flatnonzero(np.diff(coord)!=1)+1)
    origin=int(coord[0])
    samples=int(coord[-1]-origin+1)*640
    signed=np.zeros(samples,np.int16)
    model=runtime.load_models()
    for row in runs:
        slot=int(coord[row[0]])-origin
        values=render(words[row],coord[row],model)["quadrature"]
        signed[slot*640:(slot+len(row))*640]=values.ravel()
    previous_wav=ROOT/"work/original-iq-listening/6140-music.wav"
    prior,rate=sf.read(previous_wav,dtype="int16")
    assert rate==32000
    # The first or last recovered coordinate may change the signed file extent.
    shared_lo=max(origin,int(previous_coord[0]))
    shared_hi=min(int(coord[-1]),int(previous_coord[-1]))+1
    p0=shared_lo-int(previous_coord[0])
    p1=shared_hi-int(previous_coord[0])
    a0=shared_lo-origin
    a1=shared_hi-origin
    old=prior.reshape(-1,640)[p0:p1]
    current=signed.reshape(-1,640)[a0:a1]
    both=np.isin(np.arange(shared_lo,shared_hi),previous_coord)
    additions=np.split(np.asarray(extra),np.flatnonzero(np.diff(extra)!=1)+1)
    longest=max(additions,key=len)
    loc=min(max(int((longest[0]+longest[-1])//2)-300,origin),int(coord[-1])+1-600)
    audition=signed[(loc-origin)*640:(loc+600-origin)*640]
    excerpt=HERE/"6140-restored-music-12s.flac"
    sf.write(excerpt,audition,32000,subtype="PCM_16")
    check,rate=sf.read(excerpt,dtype="int16")
    assert rate==32000 and np.array_equal(check,audition)
    restored=signed.reshape(-1,640)[np.asarray(extra)-origin]
    return dict(origin=origin,samples=samples,received_words=len(coord),new_words=len(extra),
        unchanged_shared_supported_samples=int(np.count_nonzero(old[both]==current[both])),
        shared_supported_samples=int(both.sum())*640,natural_runs=len(runs),new_run_positions=[[int(a[0]),len(a)] for a in additions],
        added_slots_nonzero_samples=int(np.count_nonzero(restored)),new_slots_peak=int(np.abs(restored.astype(np.int32)).max()),
        observed_gap_samples=samples-len(coord)*640,prior_music_sha256=pilot.sha(previous_wav),
        signed_pcm_sha256=sha256(signed.astype("<i2",copy=False)).hexdigest(),reference_code=pilot.sha(STUDY/"anchor.py"),
        excerpt=excerpt.name,excerpt_start=loc,excerpt_sha256=pilot.sha(excerpt))


if __name__ == "__main__":
    raw_record=CLOCK/"guard-harmonics/pilot-native.json"
    rec=pilot.read(raw_record)
    with TemporaryDirectory(dir=os.environ.get("TMPDIR")) as scratch:
        now,previous,combined,direct=independent_transport(Path(scratch),rec)
        result=reference(now,previous,direct["extra_words"])
        pilot.save(HERE/"reference.json", dict(source=rec["source"],measured_arms=pilot.sha(raw_record),
            native=combined,direct=direct,audio=result,code=pilot.sha(Path(__file__))))
