"""Check the released pre-score seals, signed routes and complete deployment decision."""
from pathlib import Path

import numpy as np

import study as s
import router
from score_fresh import CHOICES


def run():
    s.register()
    fit = s.read(s.HERE/"fit.json")
    checks = {"model.npz":fit["model"],"router.py":fit["router"],"fit.py":fit["trainer"]}
    seal = s.read(s.HERE/"forecasts.json")
    fresh = s.read(s.HERE/"fresh-scores.json")
    transfer = s.read(s.HERE/"transfer-scores.json")
    repeat = s.read(s.HERE/"transfer-forecasts.json")
    takes = s.read(s.HERE/"two-rf-audit.json")
    checks.update({"fit.json":seal["trainer"],"forecast.py":seal["code"],"transfer.py":repeat["code"],
                   "score_transfer.py":transfer["evaluator"],"score_fresh.py":fresh["evaluator"],
                   "forecasts.json":takes["forecast_seal"],"transfer-forecasts.json":transfer["forecasts"],
                   "two-rf-audit.json":fresh["two_rf"]})
    assert repeat["fresh_seal"]==takes["forecast_seal"]
    assert seal["forecasts"]["a"]["sha256"]==seal["forecasts"]["b"]["sha256"]
    for name,digest in checks.items():
        s.checked(s.HERE/name,digest)
    labels = ("music","speech")
    rows = fit["folds"]
    ids = {k:{r["identity"] for r in rows if r["class_music"]==(k=="music")} for k in labels}
    assert len(ids["music"])==112 and len(ids["speech"])==16
    scenes = s.read(s.HERE/"transmission.json")["segments"]
    assert all(r["source_artist"] not in ids[r["kind"]] for r in scenes)
    expected = {k:bool(v) for k,v in fresh["gates"].items()}
    assert fresh["passes"]==all(expected.values())
    assert transfer["passes"]==all(transfer["gates"].values())
    folder = s.WORK/"forecasts"
    with np.load(s.checked(folder/"a.npz",seal["forecasts"]["a"]["sha256"])) as z:
        np.testing.assert_array_equal(z["coords"],np.arange(90000000,90004800))
        c = fit["chosen"]
        computed = router.states(z["probs"],c["threshold"],c["confirm"],c["lock"])
        np.testing.assert_array_equal(computed,z["states"])
        np.testing.assert_array_equal(router.weight(computed),z["weights"])
        np.testing.assert_array_equal(router.audio(z["speech"],z["music"],z["weights"]),z["selected"])
        for key,weight in CHOICES.items():
            states = z[weight]>=.5
            group = fresh["arms"][key]
            for kind in labels:
                indices = np.concatenate([np.arange(r["start_word"]+25,r["end_word"]-25) for r in scenes if r["kind"]==kind])
                assert np.count_nonzero(states[indices]==(kind=="music"))==group["counts"][kind][0]
                assert len(indices)==group["counts"][kind][1]
    gates = dict(donor_held_source_accuracy=fit["source_balanced_accuracy"]>=.75,source_exclusion=True,
                 signed_rf_repeat=True,fresh=bool(fresh["passes"]),a1_and_authentic=bool(transfer["passes"]))
    receipt = dict(protocol=s.REG,evaluation=s.EVAL,checks=checks,observed_run_checksums={k:s.digest(s.HERE/k) for k in
            ("transmission.json","fresh-scores.json","transfer-scores.json","verify.py")},
            native_word_clock_verified=True,routing_decisions_verified=True,repeated_signed_samples=4800*640,
            required=gates,passes_all=all(gates.values()))
    s.write(s.HERE/"verification.json",receipt)


if __name__=="__main__":
    run()
