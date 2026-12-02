"""Compare two receptions of the same member IQ before and after one recovered packet."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
sys.path.insert(0, str(ROOT / "scripts"))
from estimate_kcbs_speech import observed
from listen_kcbs_iq import MUSIC, digest, playback_module, write_json

DATA = ROOT / "work/dec02-spectrum"
OLD = DATA / "programme-listening/member-centered"
NEW = DATA / "narrow-runtime/member"


def read(path):
    return json.loads(path.read_bytes())


def stable(clock, words, indices, grid, renderer, assets):
    pcm = np.zeros((len(grid), 640), dtype="<i2")
    for run in np.split(indices, np.flatnonzero(np.diff(clock[indices]) != 1) + 1):
        first, last = run[0], run[-1]
        if ((first and clock[first - 1] + 1 == clock[first]) or
                (last + 1 < len(clock) and clock[last] + 1 == clock[last + 1])):
            raise ValueError("A cropped run would change the listening context")
        offset = int(clock[first] - grid[0])
        for block in renderer.synthesize(words[run], clock[run], assets, stable_phase=True):
            pcm[offset:offset + len(block)] = block
            offset += len(block)
        assert offset == clock[last] + 1 - grid[0]
    return pcm


def prior_wave(folder, row, grid):
    wav = folder / row["file"]
    assert digest(wav) == row["sha256"]
    first = 20 * row["first_native_tick"] + row["first_slot"]
    with sf.SoundFile(wav) as source:
        assert source.samplerate == 32000 and source.channels == 1
        source.seek(int(grid[0] - first) * 640)
        return source.read(len(grid) * 640, dtype="int16").reshape(-1, 640)


def counts(before, after, selected):
    delta = np.abs(after[selected].astype(np.int32) - before[selected])
    return dict(words=len(delta), samples=delta.size, changed=int(np.count_nonzero(delta)),
                over_one=int((delta > 1).sum()), over_32=int((delta > 32).sum()),
                over_256=int((delta > 256).sum()), maximum=int(delta.max()),
                rms=float(np.sqrt(np.mean(delta.astype(float) ** 2))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for the stereo excerpt and results")
    directory = parser.parse_args().output
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / "results.json").exists() or (directory / "member-stable-restoration.flac").exists():
        raise FileExistsError(f"Choose a new output directory: {directory}")
    restored = read(HERE.parent / "member.json")
    note = read(HERE.parents[2] / "member-audio.json")
    output = read(NEW / "report.json")
    source_old = read(OLD / "report.json")
    assert restored["input"] == output["iq_sha256"] == source_old["iq_sha256"]
    paths = [p / "radio/diversity/transport/direct-slots.npz" for p in (OLD, NEW)]
    assert digest(paths[1]) == note["native"]
    assert digest(paths[0]) == source_old["music"]["projection_sha256"]
    (past, old_words), (now, new_words) = map(observed, paths)
    ids = np.searchsorted(now, past)
    np.testing.assert_array_equal(now[ids], past)
    np.testing.assert_array_equal(new_words[ids], old_words)
    added = np.setdiff1d(now, past, assume_unique=True)
    np.testing.assert_array_equal(added, note["first_word"] + np.asarray(note["new_positions"]))
    breaks = np.r_[0, np.flatnonzero(np.diff(now) != 1) + 1, len(now)]
    start = np.searchsorted(breaks, np.searchsorted(now, added[0]), side="right") - 1
    indices = np.arange(breaks[start], breaks[start + 1])
    grid = now[indices]
    keep = np.isin(grid, past, assume_unique=True)
    np.testing.assert_array_equal(grid[~keep], added)
    old_indices = np.flatnonzero((past >= grid[0]) & (past <= grid[-1]))
    renderer = playback_module("restored_stable_music", MUSIC / "half-hop/half_hop_runtime.py")
    assets = renderer.load_models()
    before = stable(past, old_words, old_indices, grid, renderer, assets)
    after = stable(now, new_words, indices, grid, renderer, assets)
    past_dir = DATA / "broadcast-prosody/updated-member-centered"
    old_row, = read(past_dir / "full-report.json")["files"]
    default_before = prior_wave(past_dir, old_row, grid)
    default_after = prior_wave(NEW, output["music"]["files"][0], grid)
    distance = np.maximum(added[0] - grid, grid - added[-1])
    if before[~keep].any() or default_before[~keep].any() or not after[~keep].any(axis=1).all():
        raise ValueError("Recovered coverage does not match the original gap")
    result = {}
    for name, a, b in (("default", default_before, default_after), ("stable", before, after)):
        result[name] = {label: counts(a, b, pick) for label, pick in (
            ("entire_joined_run", np.ones(len(grid), dtype=bool)), ("previously_received", keep),
            ("newly_received", ~keep), ("at_least_1s_away", distance >= 50),
            ("at_least_5s_away", distance >= 250), ("at_least_10s_away", distance >= 500))}
    assert result["default"]["entire_joined_run"]["changed"] == restored["music_comparison"]["changed_samples"]
    first = note["first_word"] - 240
    pos = int(first - grid[0])
    stereo = np.column_stack((before[pos:pos + 600].ravel(), after[pos:pos + 600].ravel()))
    clip = directory / "member-stable-restoration.flac"
    sf.write(clip, stereo, 32000, subtype="PCM_16")
    samples, rate = sf.read(clip, dtype="int16", always_2d=True)
    assert rate == 32000
    np.testing.assert_array_equal(samples, stereo)
    receipt = dict(iq=output["iq_sha256"], script=digest(Path(__file__)),
                   original_projection=digest(paths[0]), improved_projection=digest(paths[1]),
                   first_native_word=int(grid[0]), joined_run_words=len(grid),
                   restored_coordinates=added.tolist(), before_words=len(past), after_words=len(now),
                   held_fixed_words=len(past), measurements=result,
                   stereo=dict(file=clip.name, sha256=digest(clip), first_native_word=first,
                               frames=len(stereo), restored_offset_seconds=(added[0] - first).item() / 50))
    write_json(directory / "results.json", receipt)


if __name__ == "__main__":
    main()
