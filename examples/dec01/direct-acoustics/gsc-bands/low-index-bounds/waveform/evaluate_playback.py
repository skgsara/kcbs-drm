"""Compare verified native signed forecast samples with held stock and AM references."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
from model import ARMS, HERE, ROOT, FIELD, PROSODY, err, geometry, levels, pcm, rmsdb, sha, truth
from freeze import signed
from train import checked, read, save
sys.path.insert(0,str(PROSODY))
from forecast import PANELS
from score_mix import COHORT, readings
from voiced_score import estoi


def verify(r):
    base=pcm(checked(ROOT/r["carrier"],r["carrier_sha256"]))
    checked(ROOT/r["projection"],r["projection_sha256"])
    assert signed(base)==r["baseline_signed_sha256"]
    with np.load(checked(ROOT/r["patch"],r["patch_sha256"]),allow_pickle=False) as z:
        row=z["row"]
        exc={k[4:]:z[k] for k in z.files if k.startswith("exc_")}
        exc["raw"]=z["prior"]
        waves={"baseline":base.ravel()}
        for arm,meta in r["arms"].items():
            a=np.array(base)
            a[row]=z["word_"+arm]
            assert signed(a)==meta["full_signed_pcm_sha256"]
            waves[arm]=a.ravel()
    return waves,row,exc


def rms_error(x,y):
    delta=x-y
    return dict(rmse_db=err(x,y), per_band_rmse_db=np.sqrt((delta**2).mean(axis=0)).tolist(),
                centered_shape_rmse_db=float(np.sqrt(np.mean((delta-delta.mean(axis=1,keepdims=True))**2))))


def held(name,r,waves,row,pred):
    folder=FIELD/COHORT[name][0]
    manifest=read(checked(folder/"frozen.json",COHORT[name][1]))
    ref=manifest["files"]["stock"]
    target=pcm(checked(folder/ref["path"],ref["sha256"]))
    if name=="kss":
        sender=read(checked(folder/"sender.json",manifest["sender_sha256"]))
        stream=checked(folder/"speech.192",sender["stream_sha256"])
    else:
        stream=checked(folder/"forced/speech.192",manifest["stock_stream_sha256"])
    base=waves["baseline"].reshape(-1,640)
    geo=geometry(ROOT/r["projection"],r["first"],base)
    np.testing.assert_array_equal(row,geo["row"])
    exc,desired=truth(geo,stream,base,target)
    stock_scores={arm:rms_error(v,exc) for arm,v in pred.items()}
    acoustic={arm:rms_error(levels(w.reshape(-1,640)[row]),desired) for arm,w in waves.items()}
    scores=readings(name,waves)["estoi"]
    paired={arm:[v[arm]-v["baseline"] for v in scores.values()] for arm in ARMS}
    return dict(recordings=len(scores),eligible=len(row),stock_excitation=stock_scores,acoustic=acoustic,
                paired_median={a:float(np.median(g)) for a,g in paired.items()},
                improved={a:int(np.sum(np.array(g)>0)) for a,g in paired.items()},
                at_060={a:sum(v[a]>=.6 for v in scores.values()) for a in waves},
                estoi=scores,stream_sha256=sha(stream),stock_sha256=ref["sha256"])


def radio(waves,row):
    sys.path.append(str(FIELD/"open-speech/python"))
    parser=PROSODY.parents[1]/"simulcast-validation/sideband-reference/listening/compare.py"
    sp=spec_from_file_location("gsc_joint_wave_am",parser)
    side=module_from_spec(sp)
    sp.loader.exec_module(side)
    prior=read(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json")
    full,sr=sf.read(checked(FIELD/"simulcast-validation/comparison/6100.wav",prior["am_sha256"]))
    assert sr==12000 and full.ndim==1
    results={}
    for name,reference in (("full",full),("lower",side.sidebands()["lower"])):
        panels={}
        for a,b in PANELS:
            vr=side.aligned(reference,a,(b-a)*32000)
            target=vr.reshape(-1,640)
            base=waves["baseline"][a*32000:b*32000].reshape(-1,640)
            positions=row[(row>=50*a)&(row<50*b)]-50*a
            gain=10**((rmsdb(base)-rmsdb(target))/20)
            truthdb=levels(target[positions]*gain)
            scores={}
            for arm,w in waves.items():
                seg=w[32000*a:32000*b]
                scores[arm]=dict(estoi=estoi(vr,seg), acoustic=rms_error(levels(seg.reshape(-1,640)[positions]),truthdb))
            panels[f"{a}-{b}"]=dict(eligible=len(positions),seconds=b-a,arms=scores)
        results[name]=panels
    return results,dict(am_sha256=prior["am_sha256"],lower_reference_check=side.REFERENCE_PIN,am_iq_sha256=side.am.IQ)


def main():
    seal=HERE/"forecast.json"
    pin=sha(seal)
    f=read(seal)
    checked(HERE/"model.py",f["model_sha256"])
    checked(HERE/"development.json",f["development_sha256"])
    for r in f["files"].values():
        verify(r)
    corpus={}
    for name in ("kss","fleurs","nov28"):
        r=f["files"][name]
        waves,row,pred=verify(r)
        if name=="nov28":
            broadcast,refs=radio(waves,row)
        else:
            corpus[name]=held(name,r,waves,row,pred)
        del waves
        print(name,flush=True)
    gates={"positive_paired_median_both_cohorts":all(v["paired_median"]["received"]>0 for v in corpus.values())}
    for channel,h in broadcast.items():
        prim=[h[f"{a}-{b}"]["arms"] for a,b in PANELS[:2]]
        gates[channel+"_each_primary_over_four_controls"]=all(v["received"]["estoi"]>v[other]["estoi"]
                      for v in prim for other in ("baseline","mean","marginal","displaced"))
        gates[channel+"_primary_gain_005"]=float(np.mean([v["received"]["estoi"]-v["baseline"]["estoi"] for v in prim]))>=.005
        wt=[b-a for a,b in PANELS[2:]]
        gains=[h[f"{a}-{b}"]["arms"]["received"]["estoi"]-h[f"{a}-{b}"]["arms"]["baseline"]["estoi"] for a,b in PANELS[2:]]
        gates[channel+"_ancillary_positive"]=np.average(gains,weights=wt)>0
    gates={k:bool(v) for k,v in gates.items()}
    checked(seal,pin)
    save(HERE/"results.json",dict(forecast_sha256=pin,scorer_sha256=sha(Path(__file__)),sources=refs,cohorts=corpus,
                                  broadcast=broadcast,gates=gates,accepted=all(gates.values())))


if __name__=="__main__":
    main()
