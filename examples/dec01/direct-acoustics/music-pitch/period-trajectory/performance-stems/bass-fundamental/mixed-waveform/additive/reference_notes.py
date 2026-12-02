"""Measure the effect of substituting independently observed notes in the fixed bass renderer."""
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly

import access
from partial import bank, c, o, s
import score_pitch as pitch
import score_spectra as spectra

HERE = Path(__file__).resolve().parent

def render_passage(name, case, weights, gain):
    previous, present = access.waves(case, ("baseline", "candidate"))
    baseline = previous["baseline"]
    prior = s.read(s.HERE / "forecasts.json")["forecasts"][name]
    with np.load(s.checked(s.WORK / "forecasts" / prior["file"], prior["sha256"])) as data:
        estimate = data["new"]
    path = s.FIELD / f"programme-listening/nov19-{name}-reacquire/radio/diversity/transport/direct-slots.npz"
    coords, words = c.observed(s.checked(path, prior["native_projection"]))
    index = coords - case["first"]
    np.testing.assert_array_equal(index, np.flatnonzero(present))
    reference = np.full(len(baseline), np.nan)
    targets = {}
    for label, start, length in pitch.PANELS[name]:
        values, _, targets[label] = pitch.target_for(name, label)
        assert len(values) == length
        offset = round(start * 50)
        reference[offset:offset + length] = values

    output = {key: np.zeros_like(baseline) for key in ("estimated", "measured", "rotated")}
    for run in np.split(np.arange(len(index)), np.flatnonzero(np.diff(index) != 1) + 1):
        positions = index[run]
        sl = slice(positions[0], positions[-1] + 1)
        signed = baseline[sl]
        notes = estimate[sl]
        actual = reference[sl]
        available = np.isfinite(actual)
        shifted = notes.copy()
        shifted[available] = np.roll(actual[available], 100)
        low = bank(signed)
        schedules = {"estimated": notes, "measured": np.where(available, actual, notes), "rotated": shifted}
        for arm, frequencies in schedules.items():
            change = o.correction(signed, words[run], frequencies, weights) + low
            signal, clipped = o.render(signed, change, gain)
            assert clipped == 0
            output[arm][sl] = signal
    np.testing.assert_array_equal(output["estimated"], previous["candidate"])
    assert all(not signal[~present].any() for signal in output.values())
    return {"baseline": baseline, **output}, present, reference, targets


def evaluate(name, case, waves, present, reference):
    _, master, normalized, _, start, gain = spectra.REFERENCE.studio_master(name)
    length = 5500 if name == "solo" else 300
    offset = 0 if name == "solo" else 2597253360 - case["first"]
    sl = slice(offset, offset + length)
    truth = normalized if name == "solo" else master
    target = truth[start:start + length * 640].reshape(-1, 640)
    active = spectra.REFERENCE.active(target) & present[sl]
    if name != "solo":
        target = target * gain
    counts = {}
    score = {}
    for arm, signed in waves.items():
        errors = o.errors(signed[sl], target)
        score[arm] = {key: float(errors[key][active].mean()) for key in ("full", "low")}
        track = resample_poly(signed.ravel().astype(float) / 32768, 1, 2).astype("f4")
        total = np.zeros(3, dtype=int)
        for _, begin, count in pitch.PANELS[name]:
            section = slice(round(begin * 50), round(begin * 50) + count)
            q = s.pitches(track, begin, count, "query")
            total += pitch.hits(q, reference[section], present[section])
        counts[arm] = pitch.row(total)
    return dict(registered_spectrum=score, spectral_active_words=int(active.sum()),
                spectral_reference_sha256=s.raw(target), pitch=counts)


def main():
    c.register()
    fit = s.read(HERE / "fit.json")
    with np.load(s.checked(c.HERE / "weights.npz", fit["source_model"])) as data:
        weights = dict(data)
    results = {}
    previous = s.read(HERE / "pitch.json")["broadcast"]
    original = s.read(HERE / "spectra.json")["broadcast"]
    for name in ("duet", "solo"):
        case = access.cases()[name]
        waves, present, ref, targets = render_passage(name, case, weights, fit["tested"])
        row = evaluate(name, case, waves, present, ref)
        for arm, source in (("baseline", "baseline"), ("estimated", "candidate")):
            assert row["pitch"][arm] == previous[name]["arms"][source]
            for metric in ("full", "low"):
                value = original[name + "-received"]["arms"][source][metric]
                np.testing.assert_allclose(row["registered_spectrum"][arm][metric], value, rtol=1e-10)
        results[name] = dict(iq=case["iq"], projection=case["source"], targets=targets, timeline_words=len(ref),
                             supported_words=int(present.sum()), reference_notes=int((np.isfinite(ref) & present).sum()),
                             wav_pcm16={arm: s.raw(w) for arm, w in waves.items()}, **row)
        print(name, row, flush=True)
    s.save(HERE / "reference-notes.json", dict(protocol=s.digest(HERE / "reference-note-protocol.md"),
           code=s.digest(Path(__file__)), model=fit["source_model"], gain=fit["tested"],
           additive_forecasts=s.digest(HERE / "forecasts.json"), results=results))


if __name__ == "__main__":
    main()
