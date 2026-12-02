"""Put signed, correctly clocked listener errors on the published matched erasure curves."""
from pathlib import Path

import numpy as np

import evaluate as ev


def interpolate(curve,measurement):
    rates = sorted(map(int,curve))
    means = [curve[str(rate)]["mean"] for rate in rates]
    assert np.all(np.diff(means)>0)
    arms = {}
    for arm,entry in measurement["arms"].items():
        value = entry["full_db"]
        inside = means[0]<=value<=means[-1]
        arms[arm] = dict(distance_db=value,equivalent_percent=float(np.interp(value,means,rates)) if inside else None,
                         within_curve=inside,reaches_25_percent=bool(value<=curve["25"]["mean"]))
    return dict(rates=rates,calibration_db=means,threshold_25_db=curve["25"]["mean"],arms=arms)


def run():
    result = ev.HERE/"waveform-scores.json"
    measured = ev.read(result)["radio"]
    hist = ev.A1/"receipt.json"
    curve = ev.read(hist)["receivers"]["3205"]["erasure_curve_lsd_db"]
    scored = {"historical-3205":dict(calibration_sha256=ev.checked(hist),**interpolate(curve,measured["historical-3205"]))}
    for name in ("primary","second","duet"):
        path = ev.ERASURE/(name+".json")
        for shift,data in ev.read(path)["by_offset"].items():
            k = "cd-"+name if name!="duet" else ("duet" if shift=="0" else "duet"+format(int(shift),"+d"))
            scored[k] = dict(calibration_sha256=ev.checked(path),**interpolate(data["curve"],measured[k]["intact_stock"]))
    path = ev.SOLO/"quality/results.json"
    for k,source in ev.read(path)["panels"].items():
        label = "solo-"+k
        scored[label] = dict(calibration_sha256=ev.checked(path),**interpolate(source["calibration"],measured[label]["intact_stock"]))
    ev.save(ev.HERE/"erasure.json",dict(measurement_sha256=ev.checked(result),code_sha256=ev.checked(Path(__file__)),panels=scored))


if __name__=="__main__":
    run()
