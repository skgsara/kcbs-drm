"""Replay the published 20 forecasts with bounded production inference and check the real-IQ export."""
import importlib.util
from pathlib import Path

import numpy as np
import soundfile as sf

import half_hop_runtime as runtime
import halfhop as h


def run():
    spec = importlib.util.spec_from_file_location("registered_half_hop_forecast",h.HERE/"forecast.py")
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    models = runtime.load_models()
    inventory = h.read(h.HERE/"forecasts.json")["forecasts"]
    reports = {}
    for name,coords,words,source,length in frozen.sources():
        entry = inventory[name]
        assert entry["source_sha256"]==source
        with np.load(h.artist.checked(h.OUT/"forecasts"/entry["file"],entry["sha256"]),allow_pickle=False) as z:
            target = z["corrected"]
            mask = z["received"]
        check = np.zeros_like(target)
        edges = np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
        for lo,hi in zip(edges[:-1],edges[1:],strict=True):
            first = int(coords[lo]-coords[0])
            if first>=length:
                break
            pcm = np.concatenate(list(runtime.synthesize(words[lo:hi],coords[lo:hi],models)))
            n = min(hi-lo,length-first)
            check[first:first+n] = pcm[:n]
        np.testing.assert_array_equal(check,target)
        assert not check[~mask].any()
        reports[name] = dict(signed_samples=int(check.size),received=int(mask.sum()),gap=int((~mask).sum()))
        print("Replayed",name,flush=True)
    assert set(reports)==set(inventory)
    full = h.OUT/"bounded-3205"
    report = h.read(full/"report.json")
    item, = report["files"]
    path = h.artist.checked(full/"music"/item["file"],item["sha256"])
    signed,rate = sf.read(path,dtype="int16")
    assert rate==32000 and report["consumed_sample_pairs"]==360000 and report["half_hop_model_sha256"]==runtime.WEIGHTS_SHA
    with np.load(h.OUT/"forecasts/3205.npz") as z:
        np.testing.assert_array_equal(signed,z["corrected"].ravel())
    clip = h.HERE/"my-happy-country-iq-12s.flac"
    excerpt,sr = sf.read(clip,dtype="int16")
    assert sr==32000
    np.testing.assert_array_equal(excerpt,signed[120*640:720*640])
    h.write(h.HERE/"verification.json",dict(runtime_sha256=h.digest(Path(runtime.__file__)),weights_sha256=runtime.WEIGHTS_SHA,
            reference_forecasts_sha256=h.digest(h.HERE/"forecasts.json"),verification_code=h.digest(Path(__file__)),
            replayed=reports,total_signed_samples=sum(row["signed_samples"] for row in reports.values()),
            real_iq=dict(iq_sha256=report["iq_sha256"],consumed_pairs=report["consumed_sample_pairs"],native=report["projection_sha256"],
                         full_wav_sha256=item["sha256"],full_samples=len(signed),excerpt_flac_sha256=h.digest(clip),report=h.digest(full/"report.json"))))


if __name__=="__main__":
    run()
