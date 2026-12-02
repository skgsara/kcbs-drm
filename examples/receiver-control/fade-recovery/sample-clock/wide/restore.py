"""Reproduce the fixed-rate wires and signed listening excerpt on their exact native clock."""
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
import soundfile as sf

import native as n
from estimate_kcbs_speech import observed
from inspect_drm_signalling import inspect_file
from direct_kcbs_text import kcbs_identity

HERE=Path(__file__).resolve().parent
PIN="4daf5d1ab011441301b9eb9c635d45cd89b9c2205ec31778e73d368aeb9f3aa8"
FIRST=2634485980
COUNTER=43908104
PROOF=n.ROOT/"examples/receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/member-complete/results.json"
STUDY=n.ROOT/"examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin"
sys.path.insert(0,str(STUDY))
from anchor import render,runtime


def digest(x):
    return sha256(np.asarray(x,dtype="<i2").tobytes()).hexdigest()


def prepare(temp,receipt):
    radio=n.BASE/"narrow-runtime/member/radio"
    report=n.read(radio/"report.json")
    iq=Path(report["source"])
    initial=radio/"diversity/transport"
    assert n.sha(iq)==receipt["iq_sha256"] and n.sha(HERE/"native.py")==receipt["scorer"]
    channel,centered,rate=(temp/f for f in ("channel.wav","centered.wav","rate.wav"))
    n.extract(iq,channel,0.)
    n.derotate(channel,centered,report["diversity"]["fade_recovery"]["subtracted_carrier_offset_hz"])
    assert n.sha(centered)==receipt["centered_sha256"]
    samples,fs=sf.read(centered,dtype="int16")
    output,ratio,clipped=n.correction(samples,receipt["applied_ppm"])
    assert [ratio.numerator,ratio.denominator]==receipt["actual_ratio"] and clipped==receipt["clipped"]
    sf.write(rate,output,fs,subtype="PCM_16")
    del samples,output
    assert n.sha(rate)==receipt["treated_iq_sha256"]
    msc,measure=n.arm(rate,temp/"linear-time",Path(report["dream"]),"linear-time",2)
    for key,value in measure.items():
        assert receipt["new_profiles"]["linear-time"][key]==value
    cache={}
    before=n.checked_snapshot(initial,cache)
    paths=sorted({Path(s) for witnesses in n.read(initial/"provenance.json").values() for s,i in witnesses})
    assert all(kcbs_identity(inspect_file(p.with_name("signalling.bits"))["fac_services"]) for p in paths)
    summary=n.new_snapshot(temp/"union",paths+[msc],before,cache)
    after=temp/"union/transport"
    assert summary["hashes"]==receipt["combined"]["hashes"]
    final=n.checked_snapshot(after,cache)
    for row in receipt["new_packets"]:
        assert sha256(final.packets[row["tick"],row["ordinal"]]).hexdigest()==row["payload_sha256"]
    with np.load(initial/"direct-slots.npz",allow_pickle=False) as a, np.load(after/"direct-slots.npz",allow_pickle=False) as b:
        pos=np.searchsorted(b["ticks"],a["ticks"])
        np.testing.assert_array_equal(b["ticks"][pos],a["ticks"])
        known=a["direct_octet_mask"]
        assert not (known&~b["direct_octet_mask"][pos]).any()
        np.testing.assert_array_equal(a["direct_octets"][known],b["direct_octets"][pos][known])
        prior_octets=int(known.sum())
        group=np.searchsorted(b["ticks"],3*COUNTER+np.arange(3))
        np.testing.assert_array_equal(b["ticks"][group],3*COUNTER+np.arange(3))
        mask=b["direct_octet_mask"][group].reshape(60,33)
        assert np.array_equal(mask,np.broadcast_to(np.arange(33)%3!=1,mask.shape))
        words=b["direct_octets"][group].reshape(60,33)
    table_path=n.ROOT/"examples/dec01/direct-acoustics/korean-readback/mode-survey/survey.py"
    sys.path.insert(0,str(table_path.parent))
    spec=spec_from_file_location("on_air_evs_mode",table_path)
    header=module_from_spec(spec)
    spec.loader.exec_module(header)
    table=header.stock_signalling_table()
    modes=[header.decode_header(int(w[0]),table)[1] for w in words]
    body=final.groups[COUNTER]
    artifact=HERE/f"member-{COUNTER}.du"
    artifact.write_bytes(body)
    assert len(body)==3*716
    return initial,after,dict(prior_direct_octets_checked=prior_octets,new_complete_packet_sha256_verified=len(receipt["new_packets"]),
        group_counter=COUNTER,mode_counts=dict(Counter(modes)),new_word_mode_counts=dict(Counter(modes[20:])),
        group_body_file=artifact.name,group_body_sha256=n.sha(artifact),
        group_direct_22octet_sha256=sha256(words[mask].tobytes()).hexdigest(), 
        retention=summary["retention"]["byte_comparisons"],linear_time=measure)


def audition(initial,after,evidence,receipt):
    prior=n.read(PROOF)
    oldfile=n.ROOT/prior["music"]["complete_lossless_copy"]["file"]
    assert n.sha(oldfile)==prior["music"]["complete_lossless_copy"]["flac_sha256"]
    a,_=observed(initial/"direct-slots.npz")
    coords,words=observed(after/"direct-slots.npz")
    assert np.setdiff1d(coords,a).tolist()==receipt["new_22octet_words"] and not np.setdiff1d(a,coords).size
    test=np.arange(FIRST,FIRST+600)
    oldmask=np.isin(test,a)
    newmask=np.isin(test,coords)
    added=newmask & ~oldmask
    np.testing.assert_array_equal(test[added],receipt["new_22octet_words"])
    with sf.SoundFile(oldfile) as f:
        assert f.samplerate==32000 and f.channels==1 and len(f)==prior["music"]["samples"]
        f.seek(640*(FIRST-int(a[0])))
        old=f.read(600*640,dtype="int16").reshape(600,640)
    assert not old[~oldmask].any()
    output=np.zeros_like(old)
    runs=[]
    models=runtime.load_models()
    for ids in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1):
        use=(coords[ids]>=FIRST)&(coords[ids]<FIRST+600)
        if not use.any(): continue
        c=coords[ids]; data=words[ids]
        prod=np.concatenate(list(runtime.synthesize(data,c,models,stable_phase=True)))
        ref=render(data,c,models)["quadrature"]
        np.testing.assert_array_equal(prod,ref)
        assert prod.shape==(len(ids),640)
        output[c[use]-FIRST]=prod[use]
        runs.append(dict(first=int(c[0]),last=int(c[-1]),words=len(ids),independently_verified_samples=len(ids)*640,
                         signed_sample_sha256=digest(prod)))
        print("checked complete render run",runs[-1],flush=True)
    assert all(output[added].any(axis=1)) and not output[~newmask].any()
    file=HERE/"member-43908104-stable-12s.flac"
    sf.write(file,output.ravel(),32000,subtype="PCM_16")
    probe,rate=sf.read(file,dtype="int16")
    assert rate==32000 and np.array_equal(probe,output.ravel())
    change=oldmask[:,None]&(output!=old)
    y=output[added].astype(float)
    remaining=test[~newmask]
    return dict(**evidence,baseline_music_seal=n.sha(PROOF),baseline_signed_file_sha256=n.sha(oldfile),reference_code=n.sha(STUDY/"anchor.py"),
                runtime_code=n.sha(Path(runtime.__file__)),full_context_runs=runs,start_native_word=FIRST,
                excerpt_words=600,old_supported_words=int(oldmask.sum()),new_supported_words=int(newmask.sum()),
                remaining_gap_word_runs=[[int(run[0]),len(run)] for run in np.split(remaining,np.flatnonzero(np.diff(remaining)!=1)+1) if len(run)],
                retained_natively_supported_samples_changed=int(change.sum()),restored_sample_slots=int(added.sum())*640,
                restored_nonzero_samples=int(np.count_nonzero(y)),restored_peak=int(abs(y).max()),restored_rms=float(np.sqrt(np.mean(y*y))),
                prior_excerpt_sha256=digest(old),excerpt_signed_pcm_sha256=digest(output),new_word_signed_pcm_sha256=digest(output[added]),
                file=file.name,flac_sha256=n.sha(file),pcm_rail_samples=int(np.count_nonzero((output==-32768)|(output==32767))))


if __name__=="__main__":
    assert n.sha(HERE/"restoration-protocol.md")==PIN
    receipt=n.read(HERE/"native.json")
    with TemporaryDirectory(prefix="kcbs-clock-restoration-",dir="/dev/shm") as tmp:
        initial,after,evidence=prepare(Path(tmp),receipt)
        data=audition(initial,after,evidence,receipt)
        n.save(HERE/"restoration.json",dict(protocol=PIN,scorer=n.sha(Path(__file__)),native_receipt=n.sha(HERE/"native.json"),**data))
