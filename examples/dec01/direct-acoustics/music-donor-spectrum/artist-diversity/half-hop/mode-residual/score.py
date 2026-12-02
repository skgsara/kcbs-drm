"""Compare all sealed signed forecasts at the previously registered native clocks."""
from pathlib import Path

import numpy as np

from prepare import HERE, OUT, PROTOCOL, h
import evaluate as parent


def main():
    h.artist.checked(HERE/"protocol.md", PROTOCOL)
    path = HERE/"forecasts.json"
    forecast = h.read(path)
    previous = h.read(h.artist.checked(h.HERE/"forecasts.json", forecast["prior"]))
    prior = h.read(h.HERE/"waveform-scores.json")
    assert set(forecast["forecasts"]) == set(previous["forecasts"]) and len(forecast["forecasts"]) == 20
    assert forecast["protocol"] == PROTOCOL and previous["model_sha256"] == prior["model_sha256"]
    assert h.digest(h.HERE/"evaluate.py") == prior["scorer_sha256"]
    h.artist.checked(h.HERE/"score-protocol.md", parent.PROTO)
    waves, coords, integrity = {}, {}, {}
    for name, row in forecast["forecasts"].items():
        base = previous["forecasts"][name]
        with np.load(h.artist.checked(OUT/"forecasts"/row["file"],row["sha256"])) as z:
            w = {a:z[a] for a in parent.ARMS}
            received, ticks, tcx = z["received"],z["coordinates"],z["tcx"]
            assert z["model_hash"].item() == forecast["model_sha256"] and not (tcx & ~received).any()
        with np.load(h.artist.checked(h.OUT/"forecasts"/base["file"],base["sha256"])) as z:
            np.testing.assert_array_equal(w["baseline"], z["corrected"])
            np.testing.assert_array_equal(received,z["received"])
            np.testing.assert_array_equal(ticks,z["coordinates"])
        for arm, audio in w.items():
            assert audio.shape == (len(ticks),640) and audio.dtype == np.int16 and not audio[~received].any()
            np.testing.assert_array_equal(audio[~tcx],w["baseline"][~tcx])
            assert row["rail_counts"][arm] == int(np.count_nonzero((audio == -32768) | (audio == 32767)))
        waves[name], coords[name] = w,int(ticks[0])
        integrity[name] = dict(baseline_pcm=parent.raw(w["baseline"]),eligible=int(tcx.sum()),
                               received=int(received.sum()),words=len(ticks),rail_counts=row["rail_counts"])
    for arm in parent.ARMS:
        np.testing.assert_array_equal(waves["3205"][arm],waves["6140"][arm])
    radio = parent.performances(waves, coords)
    fma = {k:parent.compare(waves[k],v,parent.active(v)) for k,v in parent.fma_cases()}
    def check_base(row, old):
        diff = row["arms"]["baseline"]["full_db"] - old["arms"]["corrected"]["full_db"]
        if abs(diff) >= .001:
            raise ValueError("Baseline departed from its previously published score")
    for k, row in fma.items():
        check_base(row,prior["fma"][k])
    for k, row in radio.items():
        if k.startswith("historical-"):
            check_base(row,prior["radio"][k])
        else:
            for ref in ("master","intact_stock"):
                check_base(row[ref],prior["radio"][k][ref])
    controls = ("baseline","renderer","shuffle")
    delta = np.array([[v["corrected_gain_over"][arm]["full_db"] for arm in controls] for v in fma.values()])
    indices = np.random.default_rng(parent.SEED).integers(len(delta),size=(parent.DRAWS,len(delta)))
    boot = np.median(delta[indices],axis=1)
    artists = {arm:dict(median_gain=float(np.median(delta[:,j])),improving=int((delta[:,j]>0).sum()),
                        artist_bootstrap95=np.quantile(boot[:,j],[.025,.975]).tolist())
               for j,arm in enumerate(controls)}
    def gain(row):
        return row["corrected_gain_over"]["baseline"]["full_db"]
    a1 = radio["historical-3205"]["corrected_gain_over"]
    gates = dict(historical_A1=a1["baseline"]["full_db"]>0,
                 both_cd_masters=all(gain(radio[k]["master"])>0 for k in ("cd-primary","cd-second")),
                 fma_artist_median=artists["baseline"]["median_gain"]>=.1,
                 fma_artist_count=artists["baseline"]["improving"]>=10,
                 positional_controls=all(a1[k]["full_db"]>0 and artists[k]["median_gain"]>0
                                         for k in ("renderer","shuffle")),
                 nov19_transfer=all(gain(radio[k][ref])>0 for k in ("duet","solo-primary-received")
                                    for ref in ("master","intact_stock")),
                 safe_signed_output=all(row["rail_counts"]["corrected"]<=row["rail_counts"]["baseline"]
                                        for row in integrity.values()))
    h.write(HERE/"waveform-scores.json",dict(protocol=PROTOCOL,forecasts=h.digest(path),scorer=h.digest(Path(__file__)),
             parent_scorer=prior["scorer_sha256"],integrity=integrity,artist_summary=artists,
             fma=fma,radio=radio,gates=gates,accepted=all(gates.values())))
    print(artists,gates,flush=True)


if __name__=="__main__":
    main()
