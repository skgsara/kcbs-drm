"""Score the frozen quadrature against the entire pre-existing two-radio timing test."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
sys.path[:0] = [str(HERE.parent), str(ROOT / "examples/receiver-control/fade-recovery/narrow-lines/listener/peer")]
import check_peer as prior
from anchor import render, runtime
from disagreement import diagnose, run_edges


def digest_pcm(wave):
    return sha256(wave.astype("<i2", copy=False).tobytes()).hexdigest()


def one_radio(case, grid, models):
    coords = case["coords"]
    tick, slot = divmod(coords, 20)
    words = case["octets"][np.searchsorted(case["ticks"], tick), slot]
    ranges = np.split(np.arange(len(coords)), np.flatnonzero(np.diff(coords) != 1) + 1)
    output = {arm: np.zeros((len(grid), 640), dtype="<i2") for arm in ("current", "quadrature")}
    received = np.isin(grid, coords, assume_unique=True)
    item, = case["doc"]["music"]["files"]
    origin = item["first_native_tick"] * 20 + item["first_slot"]
    rendered = []
    with sf.SoundFile(case["folder"] / item["file"]) as wav:
        for indices in ranges:
            native = coords[indices]
            if native[0] > grid[-1] or native[-1] < grid[0]:
                continue
            part = render(words[indices], native, models)
            wav.seek((native[0] - origin) * 640)
            expected = wav.read(len(native) * 640, dtype="int16").reshape(-1, 640)
            np.testing.assert_array_equal(part["current"], expected)
            use = (native >= grid[0]) & (native <= grid[-1])
            for arm, wave in output.items():
                wave[native[use] - grid[0]] = part[arm][use]
            rendered.append([int(native[0]), len(native)])
        wav.seek((grid[0] - origin) * 640)
        whole = wav.read(len(grid) * 640, dtype="int16").reshape(-1, 640)
        np.testing.assert_array_equal(output["current"], whole)
    arms = {}
    for arm, wave in output.items():
        assert not np.any(wave[~received])
        rails = int(((wave == -32768) | (wave == 32767)).sum())
        arms[arm] = dict(signed_pcm_sha256=digest_pcm(wave), rails=rails,
                         gap_nonzero_samples=int(np.count_nonzero(wave[~received])))
        assert rails == 0
    receipt = dict(source=case["doc"]["iq_sha256"], projection=case["doc"]["music"]["projection_sha256"],
                   production_wav=item["sha256"], complete_natural_runs=rendered,
                   current_samples_compared=sum(n for _, n in rendered) * 640, timeline_present=int(received.sum()),
                   timeline_missing=int((~received).sum()), timeline_arms=arms)
    return output, receipt


def main():
    historical = prior.peer.read(prior.HERE / "results.json")
    left, right = (prior.native(name) for name in ("member", "edogawa"))
    grid = np.arange(right["coords"][0], right["coords"][-1] + 1)
    models = runtime.load_models()
    a, member = one_radio(left, grid, models)
    b, edogawa = one_radio(right, grid, models)
    common = np.intersect1d(left["coords"], right["coords"], assume_unique=True)
    inside = common[prior.peer.interior(common, 50)]
    displaced = np.intersect1d(inside + 250, right["coords"][prior.peer.interior(right["coords"], 50)])
    matched = displaced - 250
    edge = np.setdiff1d(common, inside, assume_unique=True)
    first = historical["contiguous_interior"]["example_first_word"]
    example = np.arange(first, first + 400)
    assert (len(common), len(inside), len(matched)) == (6478, 3970, 3101)
    populations = {"all": (common, common), "inside": (inside, inside), "edges": (edge, edge),
                   "matched": (matched, matched), "displaced": (matched, displaced), "eight_seconds": (example, example)}
    start, end = map(np.asarray, zip(run_edges(left["coords"], common), run_edges(right["coords"], common), strict=True))
    distance = np.minimum(common - start.max(axis=0), end.min(axis=0) - common)
    for lo, hi in ((0, 1), (1, 5), (5, 10), (10, 25), (25, 50)):
        near = common[(distance >= lo) & (distance < hi)]
        populations[f"near_edge_{lo}_to_{hi - 1}_words"] = (near, near)
    scores = {}
    for arm in a:
        scores[arm] = {label: prior.peer.metrics(a[arm][xs - grid[0]], b[arm][ys - grid[0]])
                       for label, (xs, ys) in populations.items()}
        scores[arm]["matched_diagnostics"] = diagnose("music", left, right, matched,
            a[arm][matched - grid[0]], b[arm][matched - grid[0]])
    for label, old in (("all", "all"), ("inside", "interior"), ("matched", "same_coordinates"),
                       ("displaced", "peer_after_five_seconds"), ("eight_seconds", "contiguous_example")):
        assert scores["current"][label] == historical["pcm"]["music"][old]
    result = dict(seal=prior.peer.digest(HERE / "protocol.md"), scorer=prior.peer.digest(Path(__file__)),
                  transform=prior.peer.digest(HERE.parent / "anchor.py"), original_peer=prior.peer.digest(prior.HERE / "results.json"),
                  timeline_first=int(grid[0]), timeline_words=len(grid), member=member, edogawa=edogawa, comparison=scores)
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
