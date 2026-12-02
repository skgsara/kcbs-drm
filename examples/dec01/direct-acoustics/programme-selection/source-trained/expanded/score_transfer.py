"""Apply the registered genuine A1 and fixed-clock broadcast comparisons to sealed signed PCM."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import study as s
import evaluate_reference as benchmark
from score_fresh import CHOICES, SOUNDS, raw

sys.path.insert(0,str(s.AC/"music-waveform-training"))
from score_music import history


def routing(z,ix,wanted):
    return {arm:dict(words=int(len(z[k][ix])),correct=int(np.count_nonzero((z[k][ix]>=.5)==wanted)),
                     correct_fraction=float(np.mean((z[k][ix]>=.5)==wanted)))
            for arm,k in CHOICES.items()}


def music(z,ix,reference):
    signed = {k:z[k][ix] for k in SOUNDS}
    errors = {k:history.lsd(v,reference) for k,v in signed.items()}
    assert len({int(n) for _,n in errors.values()})==1
    values = {k:float(v) for k,(v,n) in errors.items()}
    return dict(routes=routing(z,ix,True),active_words=int(errors["music"][1]),lsd_db=values,
                signed={k:raw(v) for k,v in signed.items()},loss_vs_specialist={k:values[k]-values["music"] for k in CHOICES})


def speech(z,ix,reference,seed,am=False):
    signed = {k:z[k][ix] for k in SOUNDS}
    scalar = 32768 if am else 1.
    signals = {k:data.ravel().astype(float)/scalar for k,data in signed.items()}
    assert all(v.shape==reference.shape for v in signals.values())
    scores = {k:benchmark.estoi(reference,v,seed) for k,v in signals.items()}
    assert all(v is not None for v in scores.values())
    out = dict(routes=routing(z,ix,False),estoi=scores,seed=seed,signed={k:raw(v) for k,v in signed.items()},
               loss_vs_specialist={k:scores["speech"]-scores[k] for k in CHOICES})
    if am:
        out["rotated_reference_estoi"] = {k:benchmark.estoi(np.roll(reference,5*32000),v,seed) for k,v in signals.items()}
    return out


def run():
    s.register()
    seal = s.read(s.HERE/"transfer-forecasts.json")
    assert seal["fresh_seal"]==s.digest(s.HERE/"forecasts.json")
    paths = {k:s.checked(s.WORK/"transfer"/r["file"],r["sha256"]) for k,r in seal["cases"].items()}
    old_music = benchmark.music_receipts()
    old_speech = benchmark.speech_receipts()
    music_pins = s.read(s.checked(s.AC/"music-waveform-training/result.json",old_music["old_results_sha256"]))
    results = {}
    for name in benchmark.MUSIC:
        reference = np.load(s.FIELD/"music-waveform-training/input/pcm"/(name+".npy"),allow_pickle=False)
        assert raw(reference)==music_pins["folds"][name]["stock_pcm_sha256"]
        with np.load(paths[name],allow_pickle=False) as z:
            r = music(z,slice(None),reference)
        assert abs(r["lsd_db"]["music"]-old_music["folds"][name]["arms"]["coarse"]["low_band_lsd_db"])<1e-7
        results[name] = r
    for name in benchmark.SPEECH:
        pin = old_speech[name]
        reference = np.fromfile(s.checked(benchmark.A1/name/"clean.pcm",pin["registered_stock_pcm_sha256"]),"<i2")
        with np.load(paths[name],allow_pickle=False) as z:
            r = speech(z,slice(None),reference,20261206+pin["calibration_fold"])
        assert abs(r["estoi"]["speech"]-pin["arms"]["waveform"]["pcm16_estoi"])<1e-9
        results[name] = r
    ids,_,stock,_,_,music_provenance = history.reference()
    assert music_provenance==old_music["historical_reference"]
    cut = slice(history.START,history.STOP)
    np.testing.assert_array_equal(ids[cut],benchmark.FIXED)
    for name in benchmark.AIR[:2]:
        with np.load(paths[name],allow_pickle=False) as z:
            ix = np.searchsorted(z["coords"],benchmark.FIXED)
            np.testing.assert_array_equal(z["coords"][ix],benchmark.FIXED)
            results[name] = music(z,ix,stock.reshape(-1,640)[cut])
    official = s.read(s.checked(s.ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json",
            "1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1"))
    am,rate = sf.read(s.checked(s.FIELD/"simulcast-validation/comparison/6100.wav",official["am_sha256"]))
    assert rate==12000
    air = []
    with np.load(paths["nov28"],allow_pickle=False) as z:
        for interval in official["intervals"]:
            if not interval["primary"]:
                continue
            a,b = interval["seconds"]
            ref = benchmark.am_grid(am,a,(b-a)*32000)
            air.append(dict(seconds=[a,b],**speech(z,slice(a*50,b*50),ref,benchmark.SEED,am=True)))
        # The independent multilingual timetable identifies speech throughout both excerpts.
        stable = {f"{a}-{b}":routing(z,slice(a*50,b*50),False) for a,b in [(38,51),(57,114)]}
    with np.load(paths["nov19-solo"],allow_pickle=False) as z:
        c = z["coords"]
        ix = (c>=c[0])&(c<c[0]+110*50)
        solo = dict(seconds=[0,110],timeline=5500,received=int(ix.sum()),coverage=float(ix.sum()/5500),
                    routes=routing(z,ix,True))
    med_s = float(np.median([results[k]["loss_vs_specialist"]["selected"] for k in benchmark.SPEECH]))
    med_m = float(np.median([results[k]["loss_vs_specialist"]["selected"] for k in benchmark.MUSIC]))
    gates = dict(a1_speech=med_s<=.010,a1_music=med_m<=.50,
                 nov27_music=all(results[k]["loss_vs_specialist"]["selected"]<=.10 for k in benchmark.AIR[:2]),
                 nov28_speech=all(r["loss_vs_specialist"]["selected"]<=.010 for r in air))
    s.write(s.HERE/"transfer-scores.json",dict(protocol=s.REG,evaluation=s.EVAL,forecasts=s.digest(s.HERE/"transfer-forecasts.json"),
        evaluator=s.digest(Path(__file__)),a1_median_speech_loss=med_s,a1_median_music_loss_db=med_m,
        sources=results,nov28=air,am_sha256=official["am_sha256"],nov27_reference=music_provenance,
        nov19_solo=solo,nov28_stable=stable,gates=gates,passes=all(gates.values())))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
