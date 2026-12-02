"""Verify the additional 3205 kHz listening samples and publish a channel-aligned comparison."""
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
from verify import ORIGINAL, WORK, read, save, sha


def load(folder, expected_hash):
    report = read(folder / "report.json")
    item, = report["music"]["files"]
    path = folder / item["file"]
    assert sha(path) == item["sha256"] == expected_hash
    wave, rate = sf.read(path, dtype="int16")
    assert rate == 32000 and wave.size % 640 == 0
    mask = np.zeros(wave.size // 640, bool)
    for position, length in item["received_ranges"]:
        mask[position:position+length] = True
    words = wave.reshape(-1, 640)
    assert not words[~mask].any()
    return report, words, mask, item["first_native_tick"]*20+item["first_slot"]


def main():
    title = "original-3205"
    now = read(HERE / "replays.json")["cases"][title]
    old_folder = ORIGINAL / "current-3205"
    prior = read(HERE.parents[2] / "programme-listening/original-auditions/current/replays.json")
    old_pin = prior["3205"]["whole_wavs"]["music"]["wav_sha256"]
    assert now["input"] == prior["3205"]["iq"]
    old, left, was, first = load(old_folder, old_pin)
    new, right, received, begin = load(WORK / title, now["wav"]["music"]["sha256"])
    assert first == begin and old["iq_sha256"] == new["iq_sha256"] and left.shape == right.shape
    assert not (was & ~received).any()
    added = np.flatnonzero(received & ~was)
    ranges = np.split(added, np.flatnonzero(np.diff(added) != 1) + 1)
    assert len(added) == 8
    path = WORK / title / "radio/diversity/transport/direct-slots.npz"
    with np.load(path, allow_pickle=False) as z:
        coords = (20*z["ticks"][:,None] + np.arange(20)).ravel()
        rows = np.searchsorted(coords, added + first)
        np.testing.assert_array_equal(coords[rows], added + first)
        assert (z["direct_octet_mask"].reshape(-1,33)[rows].sum(axis=1) == 22).all()
        modes = z["direct_octets"].reshape(-1,33)[rows,0].tolist()
    lo, hi = max(0, int(added[0])-100), min(len(was), int(added[-1])+101)
    assert not left[added].any() and np.all(right[added].any(axis=1))
    clip = np.column_stack((left[lo:hi].ravel(), right[lo:hi].ravel()))
    dest = HERE / "original-3205-restored.flac"
    sf.write(dest, clip, 32000, subtype="PCM_16")
    identical, sr = sf.read(dest, dtype="int16")
    assert sr == 32000
    np.testing.assert_array_equal(clip, identical)
    save(HERE / "original-3205-restored.json", dict(code=sha(Path(__file__)), iq=new["iq_sha256"],
         radio_report=sha(WORK/title/"radio/report.json"), source_modes=modes, projection=sha(path),
         native_first_file=first, excerpt_start_word=first+lo, excerpt_stop_exclusive=first+hi,
         seconds=(hi-lo)/50, rate=32000, audio=sha(dest), origin_seconds=lo/50,
         old_music=old_pin, new_music=now["wav"]["music"]["sha256"],
         left_received=int(was[lo:hi].sum()),right_received=int(received[lo:hi].sum()),
         restored=[dict(first=int(a[0]+first),words=len(a), start_in_clip=(int(a[0])-lo)/50,
                        stop_in_clip=(int(a[-1])+1-lo)/50) for a in ranges]))


if __name__ == "__main__":
    main()
