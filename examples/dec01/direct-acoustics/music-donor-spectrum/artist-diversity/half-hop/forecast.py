"""Seal signed IQ-only and artist-test forecasts before opening comparison audio."""
from pathlib import Path

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import halfhop as h
from estimate_kcbs_speech import observed
from forecast_artists import inputs

ARMS = ("baseline","corrected","renderer","shuffle")
DIRECT = h.HERE.parents[2]
SOLO = DIRECT/"music-pitch/period-trajectory/pcm-fingerprints/solo"


def render(words,coords,assets,weights):
    baseline,prior,direct = h.original(words,coords,assets)
    delta = h.corrections(baseline,prior,direct,weights)
    return dict(baseline=baseline,**{k:h.project(baseline,v,float(weights["strength"])) for k,v in delta.items()})


def sources():
    for name,coords,words,pin in inputs():
        if name in ("3205","6140") or name.startswith("fma-"):
            yield name,coords,words,pin,len(coords)
    path = h.WORK.parent/"nov19-received-period/fixed-clock/170940/observed.npz"
    duet = h.read(DIRECT/"nov19-duet/received-period/fixed-clock/queries.json")["sources"]["170940"]
    coords,words = observed(h.artist.checked(path,duet["projection_sha256"]))
    assert np.array_equal(coords,np.arange(2597253360,2597253660))
    yield "duet",coords,words,duet["projection_sha256"],300
    solo = h.read(SOLO/"queries.json")
    path = h.WORK.parent/"nov19-received-period/173139/diversity/transport/direct-slots.npz"
    coords,words = observed(h.artist.checked(path,solo["projection"]))
    assert (int(coords[0]),len(coords))==(solo["first_native_word"],solo["total_received_words"])
    yield "solo",coords,words,solo["projection"],5500


def previous(name):
    if name=="duet":
        key = h.read(h.HERE.parent/"temporal-spectrum/within-band/forecasts.json")["forecasts"]["duet"]
        with np.load(h.artist.checked(h.WORK/"temporal/within-band/duet.npz",key["sha256"]),allow_pickle=False) as z:
            return z["baseline"].reshape(-1,640)
    if name=="solo":
        key = h.read(SOLO/"queries.json")["panels"]["primary"]
        y,sr = sf.read(h.artist.checked(SOLO/"mothers-voice-native-0-110s.flac",key["flac_sha256"]),dtype="int16")
        assert sr==32000
        return y.reshape(-1,640)
    entry = h.read(h.WORK/"bass-forecast/forecast.json")["forecasts"][name]
    with np.load(h.artist.checked(h.WORK/"bass-forecast"/entry["file"],entry["sha256"]),allow_pickle=False) as z:
        return z["augmented_bass"].reshape(-1,640)


def run():
    h.register()
    seal = h.read(h.HERE/"fit.json")
    assert seal["protocol"]==h.REG and seal["renderer"]==h.digest(Path(h.__file__))
    with np.load(h.artist.checked(h.HERE/"weights.npz",seal["weights"]),allow_pickle=False) as z:
        weights = dict(z)
    dest = h.OUT/"forecasts"
    dest.mkdir(parents=True,exist_ok=False)
    assets = h.models()
    records = {}
    for name,coords,words,source,length in sources():
        grid = np.arange(coords[0],coords[0]+length,dtype="i8")
        mask = np.zeros(len(grid),dtype=bool)
        waves = {k:np.zeros((length,640),"<i2") for k in ARMS}
        breaks = np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
        for left,right in zip(breaks[:-1],breaks[1:],strict=True):
            lo = int(coords[left]-coords[0])
            if lo>=length:
                break
            piece = render(words[left:right],coords[left:right],assets,weights)
            n = min(right-left,length-lo)
            mask[lo:lo+n] = True
            for k in ARMS:
                waves[k][lo:lo+n] = piece[k][:n]
        np.testing.assert_array_equal(waves["baseline"],previous(name))
        out = dest/(name+".npz")
        np.savez_compressed(out,**waves,coordinates=grid,received=mask,model_hash=seal["weights"])
        records[name] = dict(file=out.name,sha256=h.digest(out),source_sha256=source,first_native_word=int(grid[0]),
                 words=length,received=int(mask.sum()),baseline_replay_exact=True,
                 rail_counts={k:int(np.isin(waves[k],[-32768,32767]).sum()) for k in waves})
        if name=="3205":
            for k,v in waves.items():
                sf.write(dest/(k+"-3205.wav"),v[120:720].ravel(),32000,subtype="PCM_16")
        print("Sealed",name,length,flush=True)
    assert len(records)==20 and records["solo"]["received"]==5054
    assert records["3205"]["sha256"]==records["6140"]["sha256"]
    manifest = dict(protocol=h.REG,score_protocol=h.SCORE,model_sha256=seal["weights"],fit_sha256=h.digest(h.HERE/"fit.json"),
                  renderer_sha256=h.digest(Path(h.__file__)),code_sha256=h.digest(Path(__file__)),forecasts=records)
    h.write(dest/"forecasts.json",manifest)
    h.write(h.HERE/"forecasts.json",manifest)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
