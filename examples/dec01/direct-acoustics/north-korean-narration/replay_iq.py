"""Run the frozen northern donor equalizer on a single broadcast IQ recording."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from baseline import ROOT, listen
from estimate_kcbs_speech import observed
from model import candidate, digest


def run(a):
    with np.load(a.weights, allow_pickle=False) as z:
        coeff = {k: z[k] for k in ("mu", "sd", "zmu", "target", "coeff")}
    if a.output.exists():
        raise FileExistsError(a.output)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=a.output.parent) as tmp:
        stage = Path(tmp).resolve() / "capture"
        cmd = [sys.executable, "-B", str(listen.SPEECH / "replay_iq.py"), str(a.iq.resolve()), str(stage),
               "--graph", str(a.graph.resolve())]
        for key in ("dream", "sample_rate", "offset_hz"):
            if (value := getattr(a, key)) is not None:
                cmd += ["--" + key.replace("_", "-"), str(value)]
        if a.reacquire:
            cmd.append("--reacquire")
        subprocess.run(cmd, stdout=subprocess.DEVNULL, check=True)
        r = json.loads((stage / "report.json").read_bytes())
        result = dict(iq_sha256=r["iq_sha256"], received_slots=r["received_slots"], weights_sha256=digest(a.weights),
                      baseline_report_sha256=digest(stage / "report.json"), files=[])
        if r["files"]:
            native = stage / "receiver"
            meta = json.loads((native / "report.json").read_bytes())
            entry = meta.get("diversity", {}).get("direct_slots") or meta["direct_slots"]
            proj = native / entry["file"]
            assert digest(proj) == r["projection_sha256"]
            coords, words = observed(proj)
            result["projection_sha256"] = digest(proj)
            for i, row in enumerate(r["files"], 1):
                path = stage / row["file"]
                assert digest(path) == row["sha256"]
                rate, wave = wavfile.read(path)
                assert rate == 32000 and wave.dtype == np.int16
                out = np.zeros_like(wave)
                origin = 20 * row["first_native_tick"] + row["first_slot"]
                for start, length in row["received_ranges"]:
                    l, h = np.searchsorted(coords, (origin + start, origin + start + length))
                    assert h-l == length and np.all(np.diff(coords[l:h]) == 1)
                    span = slice(start*640, (start+length)*640)
                    out[span] = candidate(wave[span], words[l:h], coeff)
                target = stage / f"narration-{i:03}.wav"
                wavfile.write(target, rate, out)
                result["files"].append(dict(file=target.name, wav_sha256=digest(target), baseline_sha256=row["sha256"],
                                            first_native_word=origin, received_ranges=row["received_ranges"], samples=len(out)))
        with (stage / "narration.json").open("x") as f:
            f.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        stage.rename(a.output.resolve())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--graph", type=Path, default=listen.GRAPH)
    p.add_argument("--dream", type=Path)
    p.add_argument("--sample-rate", type=int)
    p.add_argument("--offset-hz", type=float)
    p.add_argument("--reacquire", action="store_true")
    with threadpool_limits(1):
        run(p.parse_args())
