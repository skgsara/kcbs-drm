"""Check sparse reception, missing octets, legacy crop coordinates and file boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from estimate_kcbs_repeat_rate import MODEL, render
from kcbs_music_repeat_rate import VISIBLE, load_model


def check_gap_cases():
    rng = np.random.default_rng(2026120372)
    model = load_model(MODEL)
    ticks = np.array([100, 101, 190], np.int64)
    words = rng.integers(0, 256, (3, 20, 33), dtype=np.uint8)
    mask = np.zeros(words.shape, bool)
    for row, slot in [(0, 17), (0, 18), (1, 3), (1, 4), (2, 0)]:
        mask[row, slot] = VISIBLE
    mask[0, 19] = VISIBLE
    mask[0, 19, 0] = False
    with TemporaryDirectory() as temp:
        work = Path(temp)
        projection = work / "original.npz"
        np.savez(projection, ticks=ticks, direct_octets=words, direct_octet_mask=mask)
        report = render(projection, work / "all", model)
        assert (report["received_words"], report["contiguous_runs"], report["silence_samples"]) == (5, 3, 4 * 640)
        files = report["files"]
        assert [(f["first_native_tick"], f["first_slot"], f["timeline_slots"], f["received_ranges"]) for f in files] == [
            (100, 17, 8, [[0, 2], [6, 2]]), (190, 0, 1, [[0, 1]])]
        with np.load(work / "all/periods.npz", allow_pickle=False) as track:
            np.testing.assert_array_equal(track["native_word"], [2017, 2018, 2023, 2024, 3800])

        def samples(folder, entry):
            with wave.open(str(work / folder / entry["file"])) as stream:
                return np.frombuffer(stream.readframes(stream.getnframes()), "<i2")

        first = samples("all", files[0])
        assert not first[2*640:6*640].any()
        for native, count, expected in [(2017, 2, first[:2*640]), (2023, 2, first[6*640:]),
                                        (3800, 1, samples("all", files[1]))]:
            folder = f"part-{native}"
            separate = render(projection, work / folder, model, native, count)
            np.testing.assert_array_equal(samples(folder, separate["files"][0]), expected)
        words[~mask] ^= 255
        changed = work / "mutated.npz"
        np.savez(changed, ticks=ticks, direct_octets=words, direct_octet_mask=mask)
        again = render(changed, work / "filler", model)
        assert (again["track_sha256"], again["files"]) == (report["track_sha256"], files)
        empty = render(projection, work / "empty", model, 2019, 4)
        assert empty["received_words"] == 0 and empty["files"] == []
    return dict(complete_words=5, runs=3, large_gap_starts_new_file=True, inserted_silent_samples=4*640,
                each_run_identical_to_independent_render=True, unreceived_filler_invariant=True,
                one_word_preserved=True, fully_unreceived_span_empty=True)


class RepeatRateTests(unittest.TestCase):
    def test_sparse_projection_resets_and_empty_range(self):
        check_gap_cases()


if __name__ == "__main__":
    unittest.main()
