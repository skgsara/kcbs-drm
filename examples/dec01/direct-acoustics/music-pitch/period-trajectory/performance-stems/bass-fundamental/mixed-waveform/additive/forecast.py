"""Freeze the residual-preserving signed correction and its equal-energy shelf on every source."""
from pathlib import Path
import numpy as np
import soundfile as sf

import partial as a
from partial import s,c


def inputs(models):
    records = s.read(c.HERE/"inputs.json")["records"]
    for r in records:
        if r["role"]!="hold":continue
        with np.load(s.checked(c.WORK/"inputs"/r["file"],r["sha256"])) as z:
            pcm,words,hz,old = [z[k] for k in ("signed","words","hz","earlier_hz")]
        yield r["id"],pcm,np.arange(len(pcm)),words,hz,old,dict(group="studio",source=r["sha256"],first=0,artist=r["artist"])
    prior = s.read(s.HERE/"forecasts.json")["forecasts"]
    for group in ("duet","solo"):
        r = prior[group]
        with np.load(s.checked(s.WORK/"forecasts"/r["file"],r["sha256"])) as z:
            coords,hz,old = z["coords"],z["new"],z["original"]
        raw = s.FIELD/f"programme-listening/nov19-{group}-reacquire/radio/diversity/transport/direct-slots.npz"
        nc,words = c.observed(s.checked(raw,r["native_projection"]))
        np.testing.assert_array_equal(nc,coords)
        folder = s.FIELD/"percussion/half-hop"
        wave, = s.read(folder/(group+"-music.json"))["files"]
        pcm,sr = sf.read(s.checked(folder/(group+"-production")/wave["file"],wave["sha256"]),dtype="int16")
        assert sr==32000
        ix = coords-r["first"]
        yield group,pcm.reshape(-1,640),ix,words,hz[ix],old[ix],dict(group="radio",source=r["native_projection"],
                  first=r["first"],iq=r["iq"],pairs=r["native_pairs"],baseline=wave["sha256"])
    directory = s.FIELD/"programme-selection"
    led = s.read(s.ROOT/"examples/dec01/direct-acoustics/programme-selection/source-trained/expanded/transfer-forecasts.json")["cases"]
    for name in ("3205","6140"):
        case = "nov27-"+name
        r = led[case]
        coords,words = c.observed(s.checked(directory/"receiver"/case/"transport/direct-slots.npz",r["native"]))
        with np.load(s.checked(directory/"source-trained/expanded/transfer"/r["file"],r["sha256"])) as z:
            np.testing.assert_array_equal(z["coords"],coords)
            pcm = z["music"]
        note = c.notes.predict(words,*models)
        yield name,pcm,coords-coords[0],words,note["new"],note["original"],dict(group="radio",source=r["native"],first=int(coords[0]),
                      iq=r["iq"],pairs=r["pairs"],baseline=r["sha256"])
    folder = s.FIELD/"music-artist-diversity/held-input"
    legacy = s.read(c.HALF/"forecasts.json")["forecasts"]
    for r in s.read(folder/"manifest.json")["sources"]:
        n = r["name"]
        with np.load(s.checked(folder/r["file"],r["sha256"])) as z:
            words = z["words"]
        p = legacy[n]
        with np.load(s.checked(c.HWORK/"forecasts"/p["file"],p["sha256"])) as z:
            pcm,coords = z["corrected"],z["coordinates"]
        note = c.notes.predict(words,*models)
        yield n,pcm,coords-coords[0],words,note["new"],note["original"],dict(group="fma",source=r["sha256"],
                    first=int(coords[0]),baseline=p["sha256"])


def run():
    c.register()
    s.checked(a.HERE/"protocol.md",a.REG)
    fit = s.read(a.HERE/"fit.json")
    assert fit["method"]==s.digest(a.HERE/"partial.py")
    with np.load(s.checked(c.HERE/"weights.npz",fit["source_model"])) as z:
        params = dict(z)
    models = c.assets()[1:]
    folder = a.WORK/"forecasts"
    folder.mkdir(exist_ok=True,parents=True)
    cases = {}
    for name,pcm,ix,words,hz,old,info in inputs(models):
        observed = np.zeros(len(pcm),bool)
        observed[ix] = True
        assert not pcm[~observed].any()
        # Store small int32 differences losslessly against the prior forecast's
        # separately checksummed baseline. Scoring reconstructs exact signed PCM.
        extra = {k:np.zeros(pcm.shape,np.int32) for k in a.ARMS[1:]}
        clips = {k:0 for k in a.ARMS}
        energy_diff = 0.
        for j in np.split(np.arange(len(ix)),np.flatnonzero(np.diff(ix)!=1)+1):
            sl = slice(ix[j[0]],ix[j[-1]]+1)
            base = pcm[sl]
            changes = a.effects(base,words[j],hz[j],old[j],params)
            for k in a.ARMS[1:]:
                wave,cut = a.o.render(base,changes[k],fit["tested"])
                extra[k][sl] = wave.astype(np.int32)-base
                clips[k] += cut
            candidate = changes["candidate"]
            own = float(candidate@candidate)
            shelf = changes["shelf"]
            if own>0:
                energy_diff = max(energy_diff,abs(float(shelf@shelf)/own-1))
        dest = folder/(name+".npz")
        np.savez_compressed(dest,**extra,received=observed)
        cases[name] = dict(**info,file=dest.name,sha256=s.digest(dest),original_pcm=s.raw(pcm),clips=clips,
                 received=int(observed.sum()),timeline=len(pcm),max_relative_shelf_energy_error=energy_diff)
    differences = {}
    for k in a.ARMS[1:]:
        with np.load(folder/"3205.npz") as x,np.load(folder/"6140.npz") as y:
            differences[k] = {label:int((x[k][sl]!=y[k][sl]).sum()) for label,sl in (("primary",slice(120,720)),("second",slice(720,1320)))}
    manifest = dict(protocol=a.REG,previous_protocol=c.REG,fit=s.digest(a.HERE/"fit.json"),code=s.digest(Path(__file__)),
               cases=cases,selected=fit["selected"],tested=fit["tested"],nov27_difference_samples=differences)
    s.save(a.HERE/"forecasts.json",manifest)


if __name__=="__main__":
    run()
