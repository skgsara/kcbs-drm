"""Verify frozen forecast lineage, held-out stock ceilings and raw-CF32 signed replay."""
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from fetch import HERE, WORK
from score import digest, estoi, read


def run():
    sources = read(WORK / "prepared.json")["sources"]
    seal = read(WORK / "forecasts.json")
    evaluation = read(WORK / "results.json")
    assert evaluation["forecast_sha256"] == digest(WORK / "forecasts.json")
    assert seal["model_code_sha256"] == digest(HERE / "model.py") and evaluation["scorer_sha256"] == digest(HERE / "score.py")
    target = seal["sources"]["nov28"]["candidate"]
    replay = read(WORK / "replay/narration.json")
    row, = replay["files"]
    assert row["wav_sha256"] == target["sha256"] == digest(WORK / "replay" / row["file"])
    assert row["samples"] == 14840 * 640 and row["received_ranges"] == [[0, 14840]]
    assert replay["weights_sha256"] == seal["frozen_weights_sha256"] and replay["weights_sha256"] == digest(WORK / "weights.npz")
    ceilings = {}
    groups = {k:v for k,v in evaluation["authored"].items() if v["seconds"]}
    groups.update({k + "_source_only":v for k,v in evaluation["source_only_additional"].items()})
    for label, group in groups.items():
        name = label.removesuffix("_source_only")
        folder = WORK / "prepared" / name
        assert digest(folder/"evaluation-stock.pcm") == group["stock_sha256"]
        assert digest(folder/"input.pcm") == sources[name]["input_pcm_sha256"]
        ix = group["admitted_blocks"]
        def samples(p):
            return np.fromfile(p,"<i2").reshape(12,-1)[ix].reshape(-1)
        ceilings[label] = estoi(samples(folder/"input.pcm"),samples(folder/"evaluation-stock.pcm"),26020320)
    return dict(registered_results_sha256=digest(WORK/"results.json"), matched_reference_stock_vs_original_estoi=ceilings,
                exact_raw_iq_replay=True, raw_iq_sha256=replay["iq_sha256"], full_wav_sha256=target["sha256"],
                samples=row["samples"], frozen_weights_sha256=replay["weights_sha256"], pre_existing_speech_wav_sha256=row["baseline_sha256"])


if __name__ == "__main__":
    with threadpool_limits(1):
        result = run()
    with (WORK / "verified.json").open("x") as out:
        out.write(json.dumps(result,indent=2,allow_nan=False,sort_keys=True)+"\n")
