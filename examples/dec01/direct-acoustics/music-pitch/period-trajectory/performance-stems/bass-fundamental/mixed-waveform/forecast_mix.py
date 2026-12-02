"""Seal the exact mixed signed carrier, proposed bass and two matched controls on all native clocks."""
from pathlib import Path
import numpy as np
import soundfile as sf

import common as c
from common import s
import overlay as o

ARMS = ("baseline","candidate","rounded","shifted")


def rounding(hz):
    return 440*2**((np.clip(np.rint(69+12*np.log2(hz/440)),28,65)-69)/12)


def mixed(pcm,words,hz,prior,params,alpha):
    waves,clips = {"baseline":pcm},{"baseline":0}
    for key,f in (("candidate",hz),("rounded",rounding(prior)),("shifted",np.roll(hz,100))):
        delta = o.correction(pcm,words,f,params)
        waves[key],clips[key] = o.render(pcm,delta,alpha)
    return waves,clips


def held(inputs,params,alpha):
    for r in inputs["records"]:
        if r["role"]!="hold":
            continue
        with np.load(s.checked(c.WORK/"inputs"/r["file"],r["sha256"])) as z:
            assert not any(k in z.files for k in ("stock","true_bass","mix_reference","bass_hz"))
            waves,clips = mixed(z["signed"],z["words"],z["hz"],z["earlier_hz"],params,alpha)
        yield r["id"],waves,clips,dict(artist=r["artist"],group="studio",input=r["sha256"],first=0,
                    received=r["words"],timeline=r["words"]),np.ones(r["words"],bool)


def fma(models,params,alpha):
    old = s.read(c.HALF/"forecasts.json")["forecasts"]
    directory = s.FIELD/"music-artist-diversity/held-input"
    for r in s.read(directory/"manifest.json")["sources"]:
        name = r["name"]
        with np.load(s.checked(directory/r["file"],r["sha256"])) as z:
            words = z["words"]
        base = old[name]
        with np.load(s.checked(c.HWORK/"forecasts"/base["file"],base["sha256"])) as z:
            pcm = z["corrected"]
            coords = z["coordinates"]
            assert len(pcm)==len(words) and z["received"].all() and np.all(np.diff(coords)==1)
        note = c.notes.predict(words,*models)
        waves,clips = mixed(pcm,words,note["new"],note["original"],params,alpha)
        yield name,waves,clips,dict(group="fma",input=r["sha256"],baseline=base["sha256"],first=int(coords[0]),
                    received=len(coords),timeline=len(coords)),np.ones(len(coords),bool)


def november_27(models,params,alpha):
    # These complete native inputs and signed current music arms were sealed in
    # the routing transfer. Each was checked against its independently received words.
    routing = (s.ROOT/"examples/dec01/direct-acoustics/programme-selection/source-trained/expanded")
    records = s.read(routing/"transfer-forecasts.json")["cases"]
    field = s.FIELD/"programme-selection"
    for freq in ("3205","6140"):
        name = "nov27-"+freq
        r = records[name]
        native = field/"receiver"/name/"transport/direct-slots.npz"
        coords,words = c.observed(s.checked(native,r["native"]))
        with np.load(s.checked(field/"source-trained/expanded/transfer"/r["file"],r["sha256"])) as z:
            pcm = z["music"]
            np.testing.assert_array_equal(coords,z["coords"])
        pitch = c.notes.predict(words,*models)
        waves,clips = mixed(pcm,words,pitch["new"],pitch["original"],params,alpha)
        mask = np.ones(len(coords),bool)
        yield freq,waves,clips,dict(group="radio",iq=r["iq"],input=r["native"],baseline=r["sha256"],pairs=r["pairs"],
                    first=int(coords[0]),received=len(coords),timeline=len(coords)),mask


def november_19(params,alpha):
    before = s.read(s.HERE/"forecasts.json")["forecasts"]
    for name in ("duet","solo"):
        r = before[name]
        folder = s.FIELD/"percussion/half-hop"
        music_file = folder/f"{name}-production/estimate-001.wav"
        item, = s.read(folder/(name+"-music.json"))["files"]
        pcm,sr = sf.read(s.checked(music_file,item["sha256"]),dtype="int16")
        assert sr==32000 and len(pcm)==r["timeline"]*640
        base = pcm.reshape(-1,640)
        with np.load(s.checked(s.WORK/"forecasts"/r["file"],r["sha256"])) as z:
            coords,obs = z["coords"],z["received"]
            hz,prior = z["new"],z["original"]
        native = s.FIELD/f"programme-listening/nov19-{name}-reacquire/radio/diversity/transport/direct-slots.npz"
        nc,words = c.observed(s.checked(native,r["native_projection"]))
        np.testing.assert_array_equal(coords,nc)
        assert not base[~obs].any()
        current = {k:np.zeros_like(base) for k in ARMS}
        totals = {k:0 for k in ARMS}
        for ix in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1):
            sl = slice(coords[ix[0]]-r["first"],coords[ix[-1]]-r["first"]+1)
            waves,clips = mixed(base[sl],words[ix],hz[sl],prior[sl],params,alpha)
            for k in ARMS:
                current[k][sl] = waves[k]
                totals[k] += clips[k]
        np.testing.assert_array_equal(current["baseline"],base)
        yield name,current,totals,dict(group="radio",iq=r["iq"],pairs=r["native_pairs"],baseline=item["sha256"],
                  input=r["native_projection"],first=r["first"],received=r["received"],timeline=r["timeline"]),obs


def run():
    c.register()
    fit = s.read(c.HERE/"fit.json")
    assert s.digest(c.HERE/"overlay.py")==fit["runtime"]
    with np.load(s.checked(c.HERE/"weights.npz",fit["weights"])) as z:
        params = dict(z)
    alpha = fit["evaluated"]
    models = c.assets()[1:]
    folder = c.WORK/"forecasts"
    folder.mkdir(exist_ok=True)
    ledger = {}
    inputs = s.read(c.HERE/"inputs.json")
    for items in (held(inputs,params,alpha),november_27(models,params,alpha),november_19(params,alpha),fma(models,params,alpha)):
        for name,waves,clips,r,mask in items:
            for v in waves.values():
                assert v.shape==(r["timeline"],640) and not v[~mask].any()
            path = folder/(name+".npz")
            np.savez_compressed(path,**waves,received=mask)
            ledger[name] = dict(**r,file=path.name,sha256=s.digest(path),clips=clips)
    common_slice = slice(120,1320)
    with np.load(folder/"3205.npz") as a,np.load(folder/"6140.npz") as b:
        # The last 400 ms can carry different outside-run context on the two
        # frequencies. Check all arms on the 12 s historical panel and report
        # the full second CD panel agreement separately, at its actual context.
        match = {}
        for k in ARMS:
            match[k] = {label:int((a[k][sl]!=b[k][sl]).sum()) for label,sl in (
                ("primary",slice(120,720)),("second",slice(720,1320)),("both",common_slice))}
    s.save(c.HERE/"forecasts.json",dict(protocol=c.REG,fit=s.digest(c.HERE/"fit.json"),code=s.digest(Path(__file__)),
             selected=fit["selected"],tested=alpha,cases=ledger,nov27_sample_differences=match))


if __name__=="__main__":
    run()
