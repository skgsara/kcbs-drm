"""Prepare a DRM-only timeline and pin the existing full-file production PCM."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
PROTOCOL = "3c0a877d268e5a5bb5a237661b719e4a5896cfde96ba691fbaf77dbafc00418c"
MODEL = "70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e"
PROJECTION = "a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e"
WAVE = "6dee5b7c844f02379a26b6847404a325337287741f1b465195c14374b25077b1"
ORIGIN_TICK = 131742453
NATIVE_ORIGIN = ORIGIN_TICK * 20
TOTAL = 14840
spec = importlib.util.spec_from_file_location("prior_envelope_study", HERE.parent / "pulse-envelope/measure.py")
envelope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(envelope)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def prior_exposure(start, end):
    spans = {"coarse_fit": (12, 51), "coarse_later_1": (138, 201), "coarse_later_2": (225, 287),
             "member_reported_window": (0, 126)}
    return {name: [max(start, a), min(end, b)] for name, (a, b) in spans.items() if max(start, a) < min(end, b)}


def freeze(native, out):
    if digest(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("changed protocol")
    report_path = native / "estimated-speech/report.json"
    sr = json.loads(report_path.read_text())
    report = json.loads((native / "report.json").read_bytes())
    source = native / "transport/direct-slots.npz"
    wav = native / "estimated-speech/estimate-001.wav"
    if (digest(source) != PROJECTION or sr["projection_sha256"] != PROJECTION or digest(wav) != WAVE
            or sr["model_sha256"] != MODEL or {s["service_id"] for s in report["services"]} != {"A00002"} or sr["status"] != "estimated"
            or sr["rate_hz"] != 32000 or sr["received_slots"] != TOTAL or sr["silence_samples"] != 0
            or len(sr["files"]) != 1 or report["estimated_speech"]["estimated_samples"] != TOTAL*640):
        raise ValueError("unexpected service, receiver projection or frozen synthesized PCM")
    file = sr["files"][0]
    info = sf.info(wav)
    if (file["first_native_tick"] != ORIGIN_TICK or file["first_slot"] != 0 or file["timeline_slots"] != TOTAL
            or file["received_ranges"] != [[0, TOTAL]] or file["sha256"] != WAVE
            or info.samplerate != 32000 or info.frames != TOTAL*640 or info.channels != 1):
        raise ValueError("production native coordinate map differs")
    with np.load(source, allow_pickle=False) as z:
        ticks = z["ticks"].astype(np.int64)
        raw, mask = z["direct_octets"], z["direct_octet_mask"]
        visible = envelope.pulses.VISIBLE
        if (not np.array_equal(ticks, np.arange(ORIGIN_TICK, ORIGIN_TICK + TOTAL//20))
                or mask.shape != (TOTAL//20, 20, 33) or not np.all(mask == visible)):
            raise ValueError("native word receipt is incomplete")
        words = np.where(mask, raw, 0).reshape(-1, 33)
    pulses = envelope.pulses.pulse_words(words).astype(np.float32)
    modes = words[:, 0]
    out.mkdir(parents=True, exist_ok=False)
    path = out / "observed.npz"
    np.savez_compressed(path, pulses=pulses, modes=modes)
    rows = []
    for i, grid in enumerate(range(0, TOTAL, 950)):
        if grid in (3800, 4750):
            continue
        lo, hi = max(300, grid), min(TOTAL, grid+950)
        supp = [int(pulses[q].any(axis=1).sum()) for q in np.array_split(np.arange(lo,hi),4)]
        rows.append(dict(grid_index=i, slots=[lo,hi], seconds=[lo/50,hi/50], received_words=hi-lo,
                         quarter_pulse_counts=supp, pulse_eligible=min(supp)>=10,
                         earlier_exposure_seconds=prior_exposure(lo/50,hi/50)))
    write_json(out / "manifest.json", dict(protocol_sha256=PROTOCOL, projection_sha256=PROJECTION,
               model_sha256=MODEL, pcm_sha256=WAVE, production_report_sha256=digest(report_path),
               observed_sha256=digest(path), origin_tick=ORIGIN_TICK,
               total_received_seconds=TOTAL/50, excluded_seconds=[[0,6],[76,114],[TOTAL/50,300]],
               eligible_seconds_before_am=sum((r["slots"][1]-r["slots"][0])/50 for r in rows if r["pulse_eligible"]),
               scheduled_seconds=sum((r["slots"][1]-r["slots"][0])/50 for r in rows), windows=rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    freeze(args.native, args.out)
