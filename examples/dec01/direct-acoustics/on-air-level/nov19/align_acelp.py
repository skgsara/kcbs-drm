"""Count distinct exact ACELP pitch words available for the registered timing test."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_subframe_pitch import subframe_pitch

NOMINATION = 2597316839
VISIBLE = np.arange(33) % 3 != 1
EXPECTED_PROJECTION = "d550cd4b248d926a341b345328911bbfed2b579870f3e46eb9d79108aa042b9b"
EXPECTED_TCX = "825c2a34d4a2525c36dd9ca31b71c9de40f24b9a0fabae2cb4f44c8e7bfc7d80"
# Half-open 16 kHz sample intervals on the MP3 grid.
SECTIONS = {
    "A_first_half": [(0, 825600)],
    "B_second_half_excluding_full_guard": [(825600, 908800), (1107200, 1651200)],
    "V_previously_untouched_guard_strips": [(908800, 937600), (1078400, 1107200)],
}
MIN_WORDS = 100


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def count_pitch(path):
    with np.load(path, allow_pickle=False) as projection:
        ticks = projection["ticks"].astype(np.int64)
        masks = projection["direct_octet_mask"][:, :, VISIBLE].reshape(-1, int(np.sum(VISIBLE)))
        values = projection["direct_octets"][:, :, VISIBLE].reshape(masks.shape)
    coords = (ticks[:, None] * 20 + np.arange(20)).ravel()
    if np.any(np.diff(coords) <= 0) or masks.dtype != bool or values.dtype != np.uint8:
        raise ValueError("unexpected native projection")
    words, known = np.zeros((len(coords), 33), np.uint8), np.zeros((len(coords), 33), bool)
    known[:, VISIBLE] = masks
    words[:, VISIBLE] = np.where(masks, values, 0)
    acelp = known[:, 0] & np.isin(words[:, 0] & 0xfc, (0x50, 0x58))
    _, lag, _ = subframe_pitch(words, known)
    has_lag = np.isfinite(lag)
    if np.any(has_lag[~acelp]):
        raise ValueError("pitch evidence outside registered ACELP modes")
    word_start = (coords - NOMINATION) * 320
    mid = word_start[:, None] + np.array([40, 120, 200, 280])
    results = {}
    for name, spans in SECTIONS.items():
        fits = np.zeros_like(has_lag)
        for start, stop in spans:
            fits |= (mid - 320 >= start) & (mid + 320 <= stop)
        eligible = fits & has_lag
        count = int(eligible.any(axis=1).sum())
        results[name] = dict(mp3_sample_intervals=spans, acelp_words_with_window=int(np.sum(acelp & fits.any(axis=1))),
                             distinct_eligible_words=count, exact_subframes_by_position=eligible.sum(axis=0).tolist(),
                             required_distinct_words=MIN_WORDS, shortfall=max(0, MIN_WORDS-count))
    full = (word_start >= 0) & (word_start < 1651200)
    return dict(whole_native_acelp_words=int(acelp.sum()), whole_native_exact_pitch_words=int(has_lag.any(1).sum()),
                nominated_full_mp3_acelp_words=int(np.sum(acelp & full)),
                nominated_full_mp3_exact_pitch_words=int(np.sum(has_lag.any(1) & full)), sections=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=ROOT/"work/dec01-iq/nov19-level/receiver/transport/direct-slots.npz")
    parser.add_argument("--output", type=Path, default=HERE/"acelp-alignment.json")
    args = parser.parse_args()
    tcx = HERE / "alignment.json"
    if digest(args.projection) != EXPECTED_PROJECTION or digest(tcx) != EXPECTED_TCX:
        raise ValueError("unexpected native source or prior timing receipt")
    result = count_pitch(args.projection)
    failed = [name for name, r in result["sections"].items() if r["shortfall"]]
    state = "insufficient_distinct_ACELP_words" if failed else "eligible_for_registered_acoustic_test"
    result.update(accepted=False, native_coordinate_at_mp3_frame_zero=None,
                  prior_unverified_nomination=NOMINATION, state=state, feasible=not failed,
                  failing_sections=failed, historical_audio_opened=False, cross_modal_scoring_performed=False,
                  protocol_sha256=digest(HERE/"acelp-alignment-protocol.md"), scorer_sha256=digest(Path(__file__)),
                  subframe_pitch_reader_sha256=digest(ROOT/"scripts/evs_direct_subframe_pitch.py"),
                  projection_sha256=EXPECTED_PROJECTION, tcx_nomination_receipt_sha256=EXPECTED_TCX)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
