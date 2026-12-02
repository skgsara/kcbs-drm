"""Check physical observation masks, reset at an inserted missing word, and zero-gain synthesis."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from forecast_fields import HERE, PRIOR, ROOT, checked, example, observation, predict, read, save, sha, trace, waveform


def main():
    study = read(HERE / "forecasts.json")
    row = study["files"]["nov28"]
    x, env, fields, live = example(row["baseline"], row["direct"], row["first"])
    path = checked(ROOT / row["direct"]["path"], row["direct"]["sha256"])
    w, mask, _ = observation(path, row["first"], len(x) // 640)
    damaged = w.copy()
    damaged[~mask] = np.random.default_rng(3391).integers(0, 256, int((~mask).sum()), dtype=np.uint8)
    np.testing.assert_array_equal(trace(damaged, mask), fields)
    gapped = live.copy()
    gapped[len(live) // 2] = False
    intervals = np.flatnonzero(np.diff(np.r_[False, gapped, False])).reshape(-1, 2)
    assert len(intervals) > 1
    a, b = max(intervals, key=lambda row: row[1]-row[0])
    with np.load(checked(HERE / "model.npz", study["model"])) as model:
        gains, active = predict(env, fields, gapped, model)
        pos = slice(2*a, 2*b+1)
        local, _ = predict(env[pos], fields[pos], gapped[a:b], model)
    np.testing.assert_array_equal(gains[2*a:2*b], local[:-1])
    # An untouched signed waveform stays sample-exact under zero phase-preserving gains.
    excerpt = x[a*640:min(b,a+80)*640]
    zeros = np.zeros((2*(len(excerpt)//640)+1, 15))
    neutral, _ = waveform(excerpt, zeros, np.ones(len(zeros), bool))
    np.testing.assert_array_equal(neutral, excerpt)
    for meta in row["arms"].values():
        fs, signed = wavfile.read(checked(ROOT / meta["path"], meta["sha256"]), mmap=True)
        assert fs == 32000 and signed.shape == x.shape and not signed.reshape(-1,640)[~live].any()
    save(HERE/"verification.json", dict(verifier=sha(Path(__file__)), forecasts=sha(HERE/"forecasts.json"),
         direct=sha(path), unavailable_octets_perturbed=int((~mask).sum()), identical_measurements=True,
         inserted_missing_word=int(len(live)//2), uninterrupted_words_checked=int(b-a),
         equal_interior_gains=True, unity_reconstruction_samples=len(neutral),
         original_silent_words=int((~live).sum()), references_used=[]))


if __name__ == "__main__":
    main()
