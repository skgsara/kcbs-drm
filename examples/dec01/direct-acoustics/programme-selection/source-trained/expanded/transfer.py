"""Freeze routes for the prior seven source-excluded A1 folds and current authentic signed arms."""
from pathlib import Path

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import study as s
import forecast
import classifier
import router
import selector
import evaluate_reference as benchmark
from estimate_kcbs_speech import observed


def read_pcm(path, checksum, n):
    pcm, rate = sf.read(s.checked(path,checksum),dtype="int16")
    assert rate==32000 and pcm.shape==(n*640,)
    return pcm.reshape(n,640)


def broadcast(name,coords,words,pin):
    n = len(coords)
    if name=="nov27-3205":
        folder = s.FIELD/"independent-harmonic-playback/nov27-revised-music"
        report = s.read(folder/"report.json")
        assert report["speech"]["profile"]=="pitch_synchronous_contextual_speech"
        assert report["music"]["half_hop_model_sha256"]=="704ad41d9ccd80068ddbc6d55f0481d67d5fff0ac21ecc5a25e9518490575b40"
        native = folder/"radio/transport/direct-slots.npz"
        signals = []
        for key in ("speech","music"):
            row, = report[key]["files"]
            assert row["received_ranges"]==[[0,n]] and row["first_native_tick"]*20+row["first_slot"]==coords[0]
            signals.append(read_pcm(folder/row["file"],row["sha256"],n))
        meta = dict(receipt=s.digest(folder/"report.json"),iq=report["iq_sha256"],pairs=report["consumed_sample_pairs"])
    elif name=="nov28":
        clean = s.AC/"voiced-pitch/broadcast-prosody/clean.json"
        report = s.read(clean)
        folder = s.FIELD/"broadcast-prosody"
        native = s.FIELD/"cf32-entry/final-6140/transport/direct-slots.npz"
        assert s.digest(native)==report["native_projection"]
        signals = [read_pcm(folder/f,report["files"][f"listening/{key}-001.wav"],n)
                   for f,key in (("nov28-selected-received.wav","speech"),("music-update/estimate-001.wav","music"))]
        clock, = s.read(folder/"music-update/report.json")["files"]
        assert clock["received_ranges"]==[[0,n]] and clock["first_native_tick"]*20+clock["first_slot"]==coords[0]
        meta = dict(receipt=s.digest(clean),iq=report["iq"],pairs=report["received_pairs"])
    else:
        folder = s.FIELD/"programme-selection/receiver/nov27-6140"
        radio = s.read(folder/"report.json")
        native = folder/radio["direct_slots"]["file"]
        assert s.digest(Path(radio["source"]))==pin["raw_iq_sha256"]
        destination = s.WORK/"transfer-radio-6140"
        destination.mkdir()
        module,prepared = forecast.listen.prepare_speech(forecast.listen.GRAPH)
        result = module.playback(folder,destination,prepared)
        forecast.harmonic.apply_received(folder,destination,result["files"])
        row, = result["files"]
        assert row["received_ranges"]==[[0,n]] and row["first_native_tick"]*20+row["first_slot"]==coords[0]
        speech = read_pcm(destination/row["file"],row["sha256"],n)
        stage = forecast.listen.playback_module("expanded_transfer_music",forecast.listen.MUSIC/"half-hop/half_hop_runtime.py")
        music = np.concatenate(list(stage.synthesize(words,coords,stage.load_models())))
        signals = [speech,music]
        meta = dict(receipt=s.digest(folder/"report.json"),iq=pin["raw_iq_sha256"],pairs=radio["consumed_sample_pairs"],
                    speech_wav=row["sha256"],music_weights=stage.WEIGHTS_SHA)
    assert s.digest(native)==pin["direct_source_sha256"]
    nc,nw = observed(native)
    np.testing.assert_array_equal(nc,coords)
    np.testing.assert_array_equal(nw,words)
    return *signals,dict(native=s.digest(native),**meta)


def gap_routes(models,folder):
    query = s.read(s.AC/"music-pitch/period-trajectory/pcm-fingerprints/solo/queries.json")
    reception = s.FIELD/"programme-listening/nov19-solo-reacquire"
    report = s.read(reception/"report.json")
    native = reception/"radio/transport/direct-slots.npz"
    radio = s.read(reception/"radio/report.json")
    if radio.get("diversity",{}).get("status")=="combined":
        native = reception/"radio"/radio["diversity"]["direct_slots"]["file"]
    nc,words = observed(s.checked(native,query["projection"]))
    assert query["iq_sha256"]==report["iq_sha256"] and nc[0]==query["first_native_word"]
    fit,trees,prior = models
    chosen = fit["chosen"]
    runs = np.split(np.arange(len(nc)),np.flatnonzero(np.diff(nc)!=1)+1)
    weights = {k:np.empty(len(nc)) for k in ("weights","vote_weights","prior_weights")}
    for ix in runs:
        x = classifier.features(words[ix])
        prob = router.probabilities(x.astype("f4"),trees)
        h = router.states(prob,chosen["threshold"],chosen["confirm"],chosen["lock"])
        weights["weights"][ix] = router.weight(h)
        weights["vote_weights"][ix] = selector.proportions(words[ix,0])[1]
        # The deployed prior centers are extracted from its actual clock and crossfade.
        silence = np.zeros((len(ix),640),dtype=np.int16)
        weights["prior_weights"][ix] = classifier.mix(words[ix],silence,silence,prior)[1]
    path = folder/"nov19-solo.npz"
    np.savez_compressed(path,coords=nc,**weights)
    return dict(file=path.name,sha256=s.digest(path),iq=query["iq_sha256"],native=s.digest(native),
                words=len(nc),timeline=query["words"],first=int(nc[0]),runs=len(runs),
                reference_query=s.digest(s.AC/"music-pitch/period-trajectory/pcm-fingerprints/solo/queries.json"))


def run():
    s.register()
    before = s.FIELD/"programme-selection/reference-inputs"
    old = s.read(s.checked(before/"seal.json","bec6e227f845281b37a661af0981c4b67a08d94b49207dda92685055b11e7b61"))
    models = forecast.load()
    folder = s.WORK/"transfer"
    folder.mkdir(parents=True,exist_ok=True)
    outputs = {}
    for name in benchmark.NAMES:
        pin = old["sources"][name]
        with np.load(s.checked(before/(name+".npz"),pin["file_sha256"]),allow_pickle=False) as z:
            coords,words = z["coords"],z["words"]
            assert np.all(np.diff(coords)==1) and len(coords)==pin["frames"]
            mod = models
            if name in benchmark.AIR:
                speech,music,meta = broadcast(name,coords,words,pin)
            else:
                speech,music = z["speech"],z["music"]
                mod = (*models[:2],classifier.load_model(s.PRIOR/"models.npz",exclude=name))
                field = "source_disjoint_music_fold" if name in benchmark.MUSIC else "source_disjoint_speech_fold"
                meta = dict(source_excluded_specialist_fold=pin[field],prior_classifier_excluded=name)
            pred = forecast.mixture(words,speech,music,mod)
        path = folder/(name+".npz")
        np.savez_compressed(path,coords=coords,**pred)
        outputs[name] = dict(file=path.name,sha256=s.digest(path),first=int(coords[0]),words=len(coords),
                             input=pin["file_sha256"],**meta)
    outputs["nov19-solo"] = gap_routes(models,folder)
    info = dict(protocol=s.REG,evaluation=s.EVAL,fit=s.digest(s.HERE/"fit.json"),
                fresh_seal=s.digest(s.HERE/"forecasts.json"),code=s.digest(Path(__file__)),cases=outputs)
    s.write(s.HERE/"transfer-forecasts.json",info)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
