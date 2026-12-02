"""Compare both sealed raw-IQ forecasts to independently recovered packet fields and stock PCM."""
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import study as s
import evaluate_control as measures
from controls_reference import DECODER_SHA

CHOICES = {"selected":"weights","prior":"prior_weights","vote":"vote_weights"}
SOUNDS = ["speech","music",*CHOICES]


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def verify_transports(generation,manifest):
    transmission = s.WORK/"authored"
    stream = s.checked(transmission/"programme.192",generation["encoded"])
    g = np.fromfile(stream,"<u2").reshape(-1,266)
    assert np.all(g[:,:2]==[0x6b21,264]) and np.isin(g[:,2:],[0x7f,0x81]).all()
    visible = np.arange(33)%3!=1
    reference = np.packbits(g[:,2:]==0x81,axis=1)[:,visible]
    assert raw(reference)==generation["direct_octets"]
    takes = {}
    for take,pin in manifest["forecasts"].items():
        folder = transmission/take
        gen = generation["variants"][take]
        iq = s.checked(folder/"challenge.wav",pin["iq"])
        info = sf.info(iq)
        assert info.samplerate==48000 and info.channels==2 and info.frames==gen["physical_pairs"] and gen["iq_sha256"]==pin["iq"]
        projection = s.checked(folder/"rx/direct-slots.npz",pin["native_projection"])
        packets = folder/"rx/transport/packets.npz"
        with np.load(projection) as p,np.load(packets) as h,np.load(s.checked(s.WORK/"forecasts"/pin["file"],pin["sha256"])) as z:
            ticks = p["ticks"]
            np.testing.assert_array_equal(ticks,h["ticks"])
            np.testing.assert_array_equal(p["packet_ok"],h["packet_ok"])
            assert np.all(np.diff(ticks)>0) and h["packets"].shape==(len(ticks),4,179)
            keep = ~np.isin((ticks//3)>>16,[0xf80,0xf81])
            assert p["packet_ok"][keep].all()
            coords = (20*ticks[keep,None]+np.arange(20)).ravel()
            np.testing.assert_array_equal(coords,z["coords"])
            assert len(coords)==len(reference)==4800
            direct = p["direct_octets"][keep].reshape(-1,33)
            received = p["received_octet_mask"][keep].reshape(-1,33)
            mask = p["direct_octet_mask"][keep].reshape(-1,33)
            assert received.all() and not direct[:,~visible].any()
            np.testing.assert_array_equal(mask,received&visible)
            np.testing.assert_array_equal(direct[:,visible],reference)
            for key in SOUNDS:
                assert z[key].shape==(len(coords),640) and z[key].dtype==np.int16
            for key in CHOICES.values():
                assert z[key].shape==(len(coords),) and np.isfinite(z[key]).all() and ((z[key]>=0)&(z[key]<=1)).all()
            native_report = s.read(s.checked(folder/"rx/report.json",pin["native_report"]))
            sig = s.read(folder/"rx/signalling.json")
            assert [row["service_id"] for row in sig["fac_services"]]==["EF0201"]
            takes[take] = dict(iq=pin["iq"],pairs=info.frames,iq_subtype=info.subtype,forecast=pin["sha256"],projection=s.digest(projection),
                packets_file=s.digest(packets),phase_ticks=len(ticks),guard_ticks=int((~keep).sum()),programme_ticks=int(keep.sum()),
                programme_valid_packets=int(p["packet_ok"][keep].sum()),total_crc_packets=native_report["rf"]["crc_valid_packets"],
                signalled_service="EF0201",coordinates=raw(coords),first=int(coords[0]),last=int(coords[-1]),
                direct22=raw(direct[:,visible]),programme_packets=raw(h["packets"][keep]),
                signed={k:raw(z[k]) for k in SOUNDS},weights={k:raw(z[k]) for k in CHOICES.values()})
    a,b = takes["a"],takes["b"]
    assert a["iq"]!=b["iq"] and a["programme_packets"]!=b["programme_packets"]
    assert all(a[k]==b[k] for k in ("pairs","coordinates","direct22","signed","weights","forecast"))
    receipt = dict(protocol=s.EVAL,forecast_seal=s.digest(s.HERE/"forecasts.json"),words=len(reference),
                   canonical_encoded=s.digest(stream),canonical_direct22=raw(reference),takes=takes,
                   evaluator=s.digest(Path(__file__)))
    s.write(s.HERE/"two-rf-audit.json",receipt)


def transitions(state,scenes):
    result = measures.transitions(state,scenes)
    matched = {b["detected_word"] for b in result["boundaries"] if b["detected_word"] is not None}
    assert len(matched)==result["captured"]
    extra = []
    for i in result["full_state_changes"]:
        if i not in matched and i+5<=len(state) and np.all(state[i:i+5]==state[i]) and (state[max(0,i-50):i]!=state[i]).any():
            extra.append(i)
    wrong_runs = []
    for scene in scenes:
        a,b = scene["start_word"],scene["end_word"]
        first = a+(50 if a else 0)
        last = b-(50 if b<len(state) else 0)
        wrong = state[first:last]!=(scene["kind"]=="music")
        for l,r in np.flatnonzero(np.diff(np.r_[False,wrong,False])).reshape(-1,2):
            wrong_runs.append(dict(source=scene["source"],first=int(first+l),end=int(first+r),length=int(r-l)))
    return dict(**result,sustained_extra=extra,misclassified_runs_outside_1s_transition_zones=wrong_runs)


def score_routes(z,scenes,target):
    n = len(target)
    assert scenes[0]["start_word"]==0 and scenes[-1]["end_word"]==n and len(scenes)==8
    assert all(a["end_word"]==b["start_word"] for a,b in zip(scenes[:-1],scenes[1:]))
    table = {}
    for key,weight_key in CHOICES.items():
        states = z[weight_key]>=.5
        data = dict(mix=z[key],speech=z["speech"],music=z["music"])
        counts = {k:np.zeros(6,dtype=int) for k in ("music","speech")}
        rows = []
        for i,r in enumerate(scenes):
            kind,start,end = r["kind"],r["start_word"],r["end_word"]
            inner = slice(start+25,end-25)
            correct = states[inner]==(kind=="music")
            active = np.mean(target[inner].astype(float)**2,axis=1)>(32768*10**(-45/20))**2
            whole = states[start:end]==(kind=="music")
            co = np.asarray([correct.sum(),len(correct),correct[active].sum(),active.sum(),whole.sum(),len(whole)])
            counts[kind] += co
            rows.append(dict(source=r["source"],kind=kind,first=start,end=end,counts=co.tolist(),
                             quality=measures.quality(data,target,kind,slice(start,end),i)))
        table[key] = dict(transitions=transitions(states,scenes),interior={k:float(c[0]/c[1]) for k,c in counts.items()},
            active_interior={k:float(c[2]/c[3]) for k,c in counts.items()},whole={k:float(c[4]/c[5]) for k,c in counts.items()},
            counts={k:c.tolist() for k,c in counts.items()},rows=rows,median_loss={k:float(np.median([
                row["quality"]["loss_against_correct_specialist"] for row in rows if row["kind"]==k])) for k in counts})
    c = table["selected"]
    gain = {k:float(np.median([v["quality"]["loss_against_correct_specialist"]-t["quality"]["loss_against_correct_specialist"]
           for v,t in zip(table["vote"]["rows"],c["rows"],strict=True) if t["kind"]==k])) for k in ("speech","music")}
    delta = float(np.mean(list(c["interior"].values()))-np.mean(list(table["vote"]["interior"].values())))
    gates = dict(interior_speech=c["interior"]["speech"]>=.9,interior_music=c["interior"]["music"]>=.9,
        all_boundaries=c["transitions"]["captured"]==7,zero_sustained_extras=not c["transitions"]["sustained_extra"],
        speech_loss=c["median_loss"]["speech"]<=.010,music_loss=c["median_loss"]["music"]<=.50,
        balanced_gain=delta>=.05,quality_gain=(gain["speech"]>=.005 and gain["music"]>=-.05) or (gain["music"]>=.10 and gain["speech"]>=-.002))
    return dict(arms=table,counts_order=["correct_interior","interior","correct_active_interior","active_interior","correct_whole","whole"],
                median_gain_over_vote=gain,balanced_gain_over_vote=delta,gates=gates,passes=all(gates.values()))


def run():
    s.register()
    manifest = s.read(s.HERE/"forecasts.json")
    assert manifest["trainer"]==s.digest(s.HERE/"fit.json")
    assert s.read(s.HERE/"transfer-forecasts.json")["fresh_seal"]==s.digest(s.HERE/"forecasts.json")
    transmission = s.WORK/"authored"
    gen = s.read(s.checked(transmission/"generation.json",s.digest(s.HERE/"transmission.json")))
    fit = s.read(s.HERE/"fit.json")
    for scene in gen["segments"]:
        assert all(r["identity"]!=scene["source_artist"] for r in fit["folds"] if r["class_music"]==(scene["kind"]=="music"))
    verify_transports(gen,manifest)
    decoder = s.checked(s.ROOT/"work/evs_gcc_independent/EVS_dec",DECODER_SHA)
    stock = transmission/"stock.pcm"
    if not stock.exists():
        subprocess.run([decoder,"-q","32",transmission/"programme.192",stock],check=True,capture_output=True)
    target = np.fromfile(stock,"<i2").reshape(4800,640)
    path = manifest["forecasts"]["a"]
    with np.load(s.checked(s.WORK/"forecasts"/path["file"],path["sha256"]),allow_pickle=False) as z:
        result = score_routes(z,gen["segments"],target)
    s.write(s.HERE/"fresh-scores.json",dict(protocol=s.REG,evaluation=s.EVAL,evaluator=s.digest(Path(__file__)),
       two_rf=s.digest(s.HERE/"two-rf-audit.json"),stock=s.digest(stock),decoder=DECODER_SHA,words=len(target),**result))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
