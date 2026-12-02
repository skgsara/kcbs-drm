"""Score the additive partials and the equal-energy shelf against the same fixed references."""
from pathlib import Path
import numpy as np

import partial as a
from partial import c,s
import access
import score_spectra as spec


def run():
    s.checked(a.HERE/"protocol.md",a.REG)
    seal = s.read(a.HERE/"forecasts.json")
    tar = s.read(c.HERE/"targets.json")
    data = access.cases()
    groups = spec.artists(data,tar["records"],access.waves)
    radio = spec.radio(data,access.waves)
    v = groups["studio"]["summary"]
    shelf = np.array([r["arms"]["shelf"]["low"]-r["arms"]["candidate"]["low"] for r in groups["studio"]["sources"].values()])
    gains = dict(median=float(np.median(shelf)),wins=int((shelf>0).sum()),sources=len(shelf))
    diff = seal["nov27_difference_samples"]
    gates = dict(selected_nonzero=bool(seal["selected"]),held_low=v["low"]["median"]>=.10,
            held_positive=v["low"]["improved"]/v["low"]["artists"]>=.60,held_full=v["full"]["median"]>=-.05,
            low_beats_shelf=gains["median"]>0,all_radio_full=all(r["gains"]["full"]>=-.05 for r in radio.values()),
            historic=all(radio["historical-"+f]["gains"]["full"]>=.02 for f in ("3205","6140")),
            cd_low=all(radio[k+"-received"]["gains"]["low"]>0 for k in ("primary","second")),
            no_clipping=all(all(v==0 for v in r["clips"].values()) for r in data.values()),
            carriers_agree=all(r["primary"]==r["second"]==0 for r in diff.values()) and
               all(s.read(c.HERE/"forecasts.json")["nov27_sample_differences"]["baseline"][k]==0 for k in ("primary","second")))
    s.save(a.HERE/"spectra.json",dict(protocol=a.REG,forecasts=s.digest(a.HERE/"forecasts.json"),source_targets=s.digest(c.HERE/"targets.json"),
            code=s.digest(Path(__file__)),metric=s.digest(c.HERE/"score_spectra.py"),studio_low_shelf=gains,
            artist_groups=groups,broadcast=radio,gates=gates,passes=all(gates.values())))


if __name__=="__main__":
    run()
