"""Seal each receiver-only signed correction on the held FMA pieces and four radios."""
from pathlib import Path
import numpy as np
from harmonics import ARMS, HERE, h, render
from importlib.util import module_from_spec, spec_from_file_location

spec=spec_from_file_location("pair_registered_parent_forecast",h.HERE/"forecast.py")
parent=module_from_spec(spec)
spec.loader.exec_module(parent)
sources=parent.sources

OUT=h.OUT/"harmonic-pairs/forecasts"


def main():
    previous=h.read(h.HERE/"forecasts.json")["forecasts"]
    fit=h.read(HERE/"fit.json")
    assert h.digest(HERE/"harmonics.py")==fit["renderer"]
    with np.load(h.artist.checked(HERE/"weights.npz",fit["weights"])) as z:
        weights=dict(z)
    OUT.mkdir(parents=True,exist_ok=True)
    ledger={}
    for name,coords,words,source,length in sources():
        old=previous[name]
        assert old["source_sha256"]==source and old["words"]==length
        with np.load(h.artist.checked(h.OUT/"forecasts"/old["file"],old["sha256"])) as z:
            base,grid,present=z["corrected"],z["coordinates"],z["received"]
        inside=(coords>=grid[0])&(coords<=grid[-1])
        np.testing.assert_array_equal(coords[inside],grid[present])
        native=np.zeros((length,33),"u1");native[present]=words[inside]
        eligible=present&(native[:,0]>=252)&((native[:,6]&24)==24)
        # Store only the revised rows. The frozen ordinary carrier supplies every other sample.
        waves={k:base.copy() for k in ARMS}
        stats=[]
        for start,end in np.flatnonzero(np.diff(np.r_[False,present,False])).reshape(-1,2):
            sl=slice(start,end)
            corrected,record=render(base[sl],native[sl],weights,fit["strength"])
            stats.append(record)
            for k in ARMS:
                waves[k][sl]=corrected[k]
        for arm,y in waves.items():
            np.testing.assert_array_equal(y[~eligible],base[~eligible])
            assert not y[~present].any()
        file=OUT/(name+".npz")
        np.savez_compressed(file,row=np.flatnonzero(eligible),**{k:y[eligible] for k,y in waves.items()})
        raw=lambda y:__import__("hashlib").sha256(y.tobytes()).hexdigest()
        ledger[name]=dict(file=file.name,sha256=h.digest(file),prior=old["sha256"],source=source,
                          first=int(grid[0]),words=length,received=int(present.sum()),eligible=int(eligible.sum()),
                          intervals=stats,signed={k:raw(v) for k,v in {"baseline":base,**waves}.items()},
                          rails={k:int(np.isin(v,[-32768,32767]).sum()) for k,v in {"baseline":base,**waves}.items()})
        print(name,int(eligible.sum()),flush=True)
    for k in (*ARMS,"baseline"):assert ledger["3205"]["signed"][k]==ledger["6140"]["signed"][k]
    h.write(HERE/"forecasts.json",dict(protocol=h.digest(HERE/"protocol.md"),code=h.digest(Path(__file__)),
            fit=h.digest(HERE/"fit.json"),prior=h.digest(h.HERE/"forecasts.json"),cases=ledger))


if __name__=="__main__":
    main()
