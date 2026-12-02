"""Seal all signed held artist and native-radio predictions before opening references."""
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location

import numpy as np

from prepare import HERE, OUT, PROTOCOL, h
from residual import render

spec = spec_from_file_location("registered_half_hop_forecast", h.HERE/"forecast.py")
parent = module_from_spec(spec)
spec.loader.exec_module(parent)
ARMS, sources = parent.ARMS, parent.sources


def main():
    h.artist.checked(HERE/"protocol.md", PROTOCOL)
    fit = h.read(HERE/"fit.json")
    assert fit["protocol"] == PROTOCOL and fit["estimator"] == h.digest(HERE/"residual.py")
    with np.load(h.artist.checked(HERE/"weights.npz", fit["weights"])) as z:
        model = dict(z)
    previous = h.read(h.HERE/"forecasts.json")
    assert previous["model_sha256"] == fit["base_model"]
    dest = OUT/"forecasts"
    dest.mkdir(parents=True, exist_ok=True)
    records = {}
    for name,coords,words,source,n in sources():
        known = previous["forecasts"][name]
        assert source == known["source_sha256"] and coords[0] == known["first_native_word"] and n == known["words"]
        with np.load(h.artist.checked(h.OUT/"forecasts"/known["file"], known["sha256"])) as z:
            baseline, grid, received = z["corrected"], z["coordinates"], z["received"]
        within = (coords >= grid[0]) & (coords <= grid[-1])
        np.testing.assert_array_equal(coords[within],grid[received])
        native = np.zeros((n,33), "u1")
        native[received] = words[within]
        tcx = (native[:,0] >= 0xfc) & received
        waves = {arm: baseline.copy() for arm in ARMS}
        for lo,hi in np.flatnonzero(np.diff(np.r_[False, received, False])).reshape(-1,2):
            for arm in ARMS[1:]:
                waves[arm][lo:hi] = render(baseline[lo:hi],native[lo:hi],model,fit["strength"],arm)
        rails = {}
        for arm, signed in waves.items():
            np.testing.assert_array_equal(baseline[~tcx], signed[~tcx])
            assert not signed[~received].any()
            rails[arm] = int(np.count_nonzero((signed == -32768) | (signed == 32767)))
        path = dest/(name+".npz")
        np.savez_compressed(path, **waves, coordinates=grid, received=received, tcx=tcx,
                            model_hash=fit["weights"])
        records[name] = dict(file=path.name,sha256=h.digest(path),prior_file_sha256=known["sha256"],
                            first_native_word=int(grid[0]),words=n,received=int(received.sum()),tcx=int(tcx.sum()),
                            source_sha256=source,rail_counts=rails,changed_ineligible_samples=0)
        print("Sealed",name, flush=True)
    assert set(records) == set(previous["forecasts"]) and len(records) == 20
    assert records["3205"]["sha256"] == records["6140"]["sha256"]
    h.write(HERE/"forecasts.json",dict(protocol=PROTOCOL,prior=h.digest(h.HERE/"forecasts.json"),
            fit=h.digest(HERE/"fit.json"),code=h.digest(Path(__file__)),model_sha256=fit["weights"],forecasts=records))


if __name__=="__main__":
    main()
