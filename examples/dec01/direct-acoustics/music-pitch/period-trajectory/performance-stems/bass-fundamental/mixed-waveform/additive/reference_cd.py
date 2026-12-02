"""Test the November 27 historical music metric using only the reference bass notes as extra information."""
from pathlib import Path
import numpy as np

import access
from partial import bank, c, o, s
import score_spectra as spectra

HERE = Path(__file__).resolve().parent


def main():
    case = access.cases()["3205"]
    previous, present = access.waves(case, ("baseline", "candidate"))
    base = previous["baseline"]
    assert len(base) == 1320 and present.all()
    native = s.FIELD / "programme-selection/receiver/nov27-3205/transport/direct-slots.npz"
    coords, words = c.observed(s.checked(native, case["source"]))
    np.testing.assert_array_equal(coords, case["first"] + np.arange(1320))
    estimates = c.notes.predict(words, *c.assets()[1:])["new"]
    reference = np.full(len(base), np.nan)
    sources = s.read(s.EARLIER / "performance-target-seal.json")["rows"]
    counts = {}
    pins = {}
    for label, first in (("cd-primary", 120), ("cd-second", 720)):
        row = sources[label]
        with np.load(s.checked(s.EARLIER / row["file"], row["sha256"])) as data:
            track = data["bass"]
        assert track.shape == (600,)
        reference[first:first+600] = track
        counts[label] = int(np.isfinite(track).sum())
        pins[label] = row["sha256"]
    valid = np.isfinite(reference)
    rotated = estimates.copy()
    rotated[valid] = np.roll(reference[valid], 100)
    frequencies = dict(estimated=estimates, measured=np.where(valid, reference, estimates), rotated=rotated)
    fit = s.read(HERE / "fit.json")
    with np.load(s.checked(c.HERE / "weights.npz", fit["source_model"])) as data:
        weights = dict(data)
    low = bank(base)
    waves = {"baseline": base}
    for arm, hz in frequencies.items():
        waves[arm], clips = o.render(base, o.correction(base, words, hz, weights) + low, fit["tested"])
        assert clips == 0
    np.testing.assert_array_equal(waves["estimated"], previous["candidate"])
    results = {}
    original = s.read(HERE/"spectra.json")["broadcast"]
    for label, first, existing in (("historical",120,"historical-3205"),
                                   ("primary",120,"primary-received"), ("second",720,"second-received")):
        if label == "historical":
            target = spectra.REFERENCE.history().astype(float).reshape(-1,640)
            gain = 1.
        else:
            _, master, _, _, start, gain = spectra.REFERENCE.studio_master(label)
            target = master[start:start+600*640].astype(float).reshape(-1,640)
        assert target.shape == (600, 640)
        active = spectra.REFERENCE.active(target)
        target *= gain
        scores = {}
        for arm, waveform in waves.items():
            errors = o.errors(waveform[first:first+600],target)
            scores[arm] = {m:float(errors[m][active].mean()) for m in ("full","low")}
        for arm, source in (("baseline","baseline"),("estimated","candidate")):
            for metric in ("full","low"):
                np.testing.assert_allclose(scores[arm][metric], original[existing]["arms"][source][metric],rtol=1e-10)
        results[label] = dict(active=int(active.sum()), reference=s.raw(target), scores=scores)
    s.save(HERE/"reference-cd.json", dict(protocol=s.digest(HERE/"reference-note-protocol.md"),
           code=s.digest(Path(__file__)), iq=case["iq"], projection=case["source"], notes=counts, sources=pins,
           gain=fit["tested"], weights=fit["source_model"], waves={k:s.raw(v) for k,v in waves.items()}, results=results))


if __name__ == "__main__":
    main()
