"""Score sealed signed samples and adjacent-bin contrast at the original broadcast clocks and gains."""
from pathlib import Path
import numpy as np
from harmonics import A, B, ARMS, HERE, h
from freeze import OUT
import evaluate as ref


def load(case,name,prior):
    old=prior[name]
    with np.load(h.artist.checked(h.OUT/"forecasts"/old["file"],case["prior"])) as z:
        base,mask=z["corrected"],z["received"]
    pcm={"baseline":base}
    with np.load(h.artist.checked(OUT/case["file"],case["sha256"])) as z:
        rows=z["row"];assert len(rows)==case["eligible"] and mask[rows].all()
        for arm in ARMS:
            y=base.copy()
            y[rows]=z[arm]
            pcm[arm]=y
    for name,y in pcm.items():
        assert ref.raw(y)==case["signed"][name] and not y[~mask].any()
    eligible=np.zeros(len(mask),dtype=bool)
    eligible[rows]=True
    return pcm,mask,eligible


def fine(waves,truth,mask):
    t=np.asarray(truth).reshape(-1,640)
    vals=lambda x:20*np.log10(1+abs(np.fft.rfft(x.astype(float)*np.hanning(640),axis=1)))
    true=vals(t[mask])
    real=true[:,A]-true[:,B]
    out={}
    for arm,samples in waves.items():
        x=vals(samples[mask]);error=(x[:,A]-x[:,B])-real
        out[arm]=float(np.sqrt(np.mean(error**2,axis=1)).mean())
    return out


def main():
    seal=h.read(HERE/"forecasts.json")
    previous=h.read(h.artist.checked(h.HERE/"forecasts.json",seal["prior"]))["forecasts"]
    cases=seal["cases"]
    radio={};first={};controls={};detail={}
    for name,truth in ref.fma_cases():
        w,mask,supported=load(cases[name],name,previous)
        active=ref.active(truth)&mask
        controls[name]=ref.compare(w,truth,active)
        detail[name]=dict(active=fine(w,truth,active),eligible=fine(w,truth,active&supported) if (active&supported).any() else {}, eligible_words=int((active&supported).sum()))
    for key in ("3205","6140","duet","solo"):
        radio[key],_,supported=load(cases[key],key,previous)
        if key=="3205":physical=supported[120:720]
        first[key]=cases[key]["first"]
    air=ref.performances(radio,first)
    history=ref.history();mask=ref.active(history)
    piece={k:v[120:720] for k,v in radio["3205"].items()}
    detail["historical"]=dict(active=fine(piece,history,mask),eligible=fine(piece,history,mask&physical),eligible_words=int((mask&physical).sum()))
    model=h.read(h.HERE/"waveform-scores.json")
    for name,r in controls.items():
        for metric in ("full_db","shape_db"):
            if metric in r["arms"]["baseline"]:
                assert abs(r["arms"]["baseline"][metric]-model["fma"][name]["arms"]["corrected"][metric])<.001
    for name,r in air.items():
        v=r if name.startswith("historical-") else r["master"]
        old=model["radio"][name];u=old if name.startswith("historical-") else old["master"]
        assert abs(v["arms"]["baseline"]["full_db"]-u["arms"]["corrected"]["full_db"])<.001
    summary={}
    for arm in ("baseline","renderer","shuffle"):
        delta=np.array([r["corrected_gain_over"][arm]["full_db"] for r in controls.values()])
        boot=np.random.default_rng(ref.SEED).choice(delta,(ref.DRAWS,len(delta)))
        summary[arm]=dict(median_gain=float(np.median(delta)),positive=int((delta>0).sum()),
                    bootstrap=np.quantile(np.median(boot,axis=1),[.025,.975]).tolist())
    gains=air["historical-3205"]["corrected_gain_over"]
    gates=dict(historical=gains["baseline"]["full_db"]>=.05,held=summary["baseline"]["median_gain"]>=.1 and summary["baseline"]["positive"]>=10,
               masters=all(air[key]["master"]["corrected_gain_over"]["baseline"]["full_db"]>0 for key in ("cd-primary","cd-second","duet","solo-primary-received")),
               stronger_than_controls=all(gains[k]["full_db"]>0 and summary[k]["median_gain"]>0 for k in ("renderer","shuffle")),
               headroom=all(r["rails"]["corrected"]<=r["rails"]["baseline"] for r in cases.values()))
    h.write(HERE/"results.json",dict(forecasts=h.digest(HERE/"forecasts.json"),source=h.digest(Path(__file__)),
        historical_threshold_db=3.516,radio=air,artists=controls,artist_summary=summary,
        pair_contrast_rmse_db=detail,gates=gates,passes=all(gates.values())))
    print(summary,gates,flush=True)


if __name__=="__main__":
    main()
