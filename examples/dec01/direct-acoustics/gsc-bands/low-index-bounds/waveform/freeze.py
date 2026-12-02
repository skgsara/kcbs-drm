"""Seal native signed treatment/control PCM before target scoring."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import soundfile as sf

from model import HERE, ROOT, FIELD, LAB, PROSODY, ARMS, aggregate, geometry, pcm, predict, render_arms, schedules, sha
from train import checked, read, save

MIX="a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c"


def signed(x):
    return sha256(np.ascontiguousarray(x,dtype="<i2")).hexdigest()


def projection(name):
    if name=="nov28":
        folder=FIELD/"programme-listening/expanded/cf32/radio"
        report=read(folder/"report.json")
        prod=report.get("diversity",{}).get("direct_slots") or report["direct_slots"]
        return checked(folder/prod["file"], read(PROSODY/"sealed.json")["projection"])
    folder=FIELD/("kss-readback-labelled" if name=="kss" else "korean-readback/bandwidth-control")
    return checked(folder/("programme-slots.npz" if name=="kss" else "a/programme-slots.npz"),
                   read(folder/"frozen.json")["projection_sha256"])


def main():
    dev=read(HERE/"development.json")
    if dev["model_sha256"]!=sha(HERE/"model.py") or dev["protocol_sha256"]!=sha(HERE/"protocol.md"):
        raise ValueError("Changed development model or protocol")
    with np.load(checked(HERE/"weights.npz",dev["weights_sha256"])) as z:
        parameters={part:{k:z[part+"_"+k] for k in ("mu","std","center","coef")} for part in ("proxy","transfer")}
    meta=read(checked(PROSODY/"mix-seal.json",MIX))
    files={}
    for name,r in meta["files"].items():
        carrier=checked(FIELD/"broadcast-prosody"/(name+"-selected-received.wav"),r["arms"]["received"]["sha256"])
        base=pcm(carrier)
        direct=projection(name)
        d=geometry(direct,r["first_word"],base)
        pred,cor,raw,limits=predict(d,parameters,dev["chosen"]["tau"])
        sched=schedules(d,cor,dev["chosen"]["strength"])
        blocks,agreement=render_arms(base,d,sched)
        row=d["row"]
        data=dict(row=row,signature=d["signature"],prior=raw,limits=limits,**{"exc_"+k:v for k,v in pred.items()})
        results={}
        keep=np.ones(len(base),bool);keep[row]=False
        outside=signed(base[keep])
        actual=aggregate(raw)
        for arm,(audio,limited) in blocks.items():
            data["word_"+arm]=audio
            full=np.array(base)
            full[row]=audio
            assert signed(full[keep])==outside
            silent=~base.any(axis=1)
            assert not full[silent].any()
            peak=int(np.abs(full.astype(np.int32)).max())
            assert peak<=31456
            results[arm]=dict(full_signed_pcm_sha256=signed(full),eligible_changed_words=int((audio!=base[row]).any(axis=1).sum()),
                              changed_samples=int((audio!=base[row]).sum()),peak=peak,locally_limited_words=limited)
            if name=="nov28" and arm=="received":
                for a,b in ((57,76),(95,114)):
                    path=HERE/f"nov28-{a}-{b}.flac"
                    samples=full[50*a:50*b].ravel()
                    sf.write(path,samples,32000,subtype="PCM_16")
                    decoded,sr=sf.read(path,dtype="int16")
                    assert sr==32000 and signed(decoded)==signed(samples)
                    results[arm][f"excerpt_{a}_{b}_sha256"]=sha(path)
        patch=LAB/(name+"-signed-words.npz")
        np.savez_compressed(patch,**data)
        a=blocks["received"][0]
        b=blocks["marginal"][0]
        files[name]=dict(carrier=str(carrier.relative_to(ROOT)),carrier_sha256=sha(carrier),baseline_signed_sha256=signed(base),
                         projection=str(direct.relative_to(ROOT)),projection_sha256=sha(direct),first=r["first_word"],words=len(base),
                         eligible=len(row), unchanged_words_sha256=outside,source_silent_words=int((~base.any(axis=1)).sum()),
                         raw_outside_joint=int(((actual<limits[:,0])|(actual>limits[:,1])).sum()),level_match_error=agreement,
                         joint_vs_marginal_changed_samples=int((a!=b).sum()),joint_vs_marginal_changed_words=int((a!=b).any(axis=1).sum()),
                         patch=str(patch.relative_to(ROOT)),patch_sha256=sha(patch),arms=results)
        print(name,len(row),agreement,flush=True)
    save(HERE/"forecast.json",dict(protocol_sha256=sha(HERE/"protocol.md"),model_sha256=sha(HERE/"model.py"),
        development_sha256=sha(HERE/"development.json"),weights_sha256=sha(HERE/"weights.npz"),freezer_sha256=sha(Path(__file__)),
        baseline_seal=MIX,files=files))


if __name__=="__main__":
    main()
