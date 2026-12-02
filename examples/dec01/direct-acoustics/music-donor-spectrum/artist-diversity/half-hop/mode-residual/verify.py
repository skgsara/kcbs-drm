"""Replay both November 27 frequencies and both November 19 native projections."""
from pathlib import Path

import numpy as np

from prepare import HERE, OUT, PROTOCOL, h, runtime
from freeze import sources
from residual import render


def main():
    h.artist.checked(HERE/"protocol.md", PROTOCOL)
    fit, seal = h.read(HERE/"fit.json"), h.read(HERE/"forecasts.json")
    with np.load(h.artist.checked(HERE/"weights.npz",fit["weights"])) as z:
        model = dict(z)
    assets = runtime.load_models()
    report = {}
    for name,coords,words,digest,n in sources():
        if name not in ("3205","6140","duet","solo"):
            continue
        row = seal["forecasts"][name]
        with np.load(h.artist.checked(OUT/"forecasts"/row["file"],row["sha256"])) as z:
            expected = {k:z[k] for k in ("baseline","corrected")}
        received = 0
        output = {k:np.zeros_like(v) for k,v in expected.items()}
        edges = np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
        for a,b in zip(edges[:-1],edges[1:],strict=True):
            lo = int(coords[a]-coords[0])
            if lo >= n:
                break
            keep = min(n-lo,b-a)
            signed = np.concatenate(list(runtime.synthesize(words[a:b],coords[a:b],assets)))
            output["baseline"][lo:lo+keep] = signed[:keep]
            output["corrected"][lo:lo+keep] = render(signed[:keep],words[a:a+keep],model,fit["strength"])
            received += int(keep)
        for arm in expected:
            np.testing.assert_array_equal(expected[arm],output[arm])
        assert digest == row["source_sha256"] and received == row["received"]
        report[name] = dict(native_projection_sha256=digest, forecast_sha256=row["sha256"], native_words=received,
                            zero_gap_words=n-received, matched_signed_samples=n*640, eligible_words=row["tcx"])
        print(name,n*640,"signed samples matched",flush=True)
    h.write(HERE/"verification.json",dict(protocol=PROTOCOL,weights=fit["weights"],forecasts=h.digest(HERE/"forecasts.json"),
            code=h.digest(Path(__file__)),source="native direct words only",cases=report))


if __name__=="__main__":
    main()
