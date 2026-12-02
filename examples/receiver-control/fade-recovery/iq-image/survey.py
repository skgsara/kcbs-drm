"""Fit a fixed analog image on directly measured positive and negative pilot frequencies."""
from itertools import combinations
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from controls import control_cases

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run import BASE, ROOT, read, save, sha

PILOTS = (750, 2250, 3000)
PROTOCOL = "86f4a007ff712d00eb4340f91a4e37782a408f96dea8e96ef404568284f145ed"
TRANSFER = HERE.parent / "narrow-lines/transfer"
NARROW = BASE / "narrow-runtime"


def observations(rate, blocks):
    time = np.arange(2 * rate) / rate
    hann = np.hanning(len(time))
    side = np.exp(2j * np.pi * 5 * time)
    rows = []
    epochs = []
    for epoch, samples in blocks:
        epochs.append(epoch)
        x = samples * hann
        power = abs(np.fft.fft(x, 4 * rate)) ** 2
        shifts = {}
        for pilot in PILOTS:
            center = 4 * pilot
            peak = center - 140 + int(np.argmax(power[center - 140:center + 141]))
            nearby = np.arange(center - 240, center + 241)
            floor = np.median(power[nearby[abs(nearby - peak) > 12]])
            if floor <= 0 or power[peak] < 10 * floor:
                continue
            a, b, c = np.log(np.maximum(1e-100, power[peak - 1:peak + 2]))
            den = 2 * (a - 2 * b + c)
            fraction = np.clip((a - c) / den, -.5, .5) if den else 0
            shifts[pilot] = (peak + fraction) / 4 - pilot
        pairs = [p for p in combinations(shifts.values(), 2) if abs(p[0] - p[1]) <= .75]
        if not pairs:
            continue
        anchor = max(pairs, key=lambda p: sum(abs(v - np.mean(p)) <= .75 for v in shifts.values()))
        for pilot, shift in shifts.items():
            if abs(shift - np.mean(anchor)) > .75:
                continue
            tone = np.exp(2j * np.pi * (pilot + shift) * time)
            positive = np.vdot(tone, x)
            image = x * tone
            rows.append((epoch, pilot, shift, positive, image.sum(), image @ side, image @ side.conj()))
    return np.asarray(rows, dtype=np.complex128).reshape(-1, 7), np.asarray(epochs)


def describe(b):
    return dict(real=float(b.real), imag=float(b.imag), magnitude=float(abs(b)), angle_degrees=float(np.angle(b, deg=True)))


def fit(p, m):
    return np.sum(p * m) / np.sum(abs(p) ** 2)


def radius(epochs, p, m, coefficient):
    blocks, index = np.unique(epochs // 4, return_inverse=True)
    n = len(blocks)
    if n < 2:
        return None
    cross = np.zeros(n, dtype=complex)
    norm = np.zeros(n)
    np.add.at(cross, index, p * m)
    np.add.at(norm, index, abs(p) ** 2)
    picks = np.random.default_rng(20261202).integers(n, size=(999, n))
    scores = cross[picks].sum(axis=1) / norm[picks].sum(axis=1)
    return float(np.quantile(abs(scores - coefficient), .95))


def evaluate(rows, epochs):
    ix = rows[:, 0].real.astype(int)
    pilot = rows[:, 1].real.astype(int)
    half = np.searchsorted(epochs, ix) >= len(epochs) // 2
    report = dict(surveyed_windows=len(epochs), supported_windows=len(np.unique(ix)),
                  per_pilot_half_rows=[int(((pilot == f) & (half == h)).sum()) for h in (False, True) for f in PILOTS])
    if not len(rows):
        return dict(**report, qualified=False, reason="no two pilots with matching offsets")
    p, m = rows[:, 3], rows[:, 4]
    b = fit(p, m)
    sides = [describe(fit(p, row)) for row in rows[:, 5:].T]
    report.update(coefficient=describe(b), block_bootstrap_radius95=radius(ix, p, m, b), displaced_mirrors=sides,
                  pilot_offset_p05_p50_p95_hz=np.quantile(rows[:, 2].real, [.05, .5, .95]).tolist())
    per_half = [len(np.unique(ix[half == h])) / max(1, len(epoch_group))
                for h, epoch_group in zip((False, True), (epochs[:len(epochs)//2], epochs[len(epochs)//2:]), strict=True)]
    report["supported_window_fraction_per_half"] = per_half
    sufficient = min(report["per_pilot_half_rows"]) >= 8 and min(per_half) >= .25
    if not sufficient:
        return dict(**report, qualified=False, reason="insufficient pilot observations")
    cells = []
    for h in (False, True):
        for f in PILOTS:
            test = (half == h) & (pilot == f)
            train = (half != h) & (pilot != f)
            beta = fit(p[test], m[test])
            cross = fit(p[train], m[train])
            error = m[test] - cross * p[test].conj()
            energy = np.sum(abs(m[test]) ** 2)
            cells.append(dict(later=h, pilot=f, measured=describe(beta), independent_prediction=describe(cross),
                              relative_amplitude=float(abs(beta) / max(abs(b), 1e-30)),
                              relative_phase_degrees=float(np.angle(beta * b.conjugate(), deg=True)),
                              heldout_energy_reduction=float(1 - np.sum(abs(error) ** 2) / max(energy, 1e-30))))
    gates = dict(plausible_amplitude=bool(.005 <= abs(b) <= .30),
                 six_stable_amplitudes=all(1 / 1.5 <= row["relative_amplitude"] <= 1.5 for row in cells),
                 six_stable_phases=all(abs(row["relative_phase_degrees"]) <= 30 for row in cells),
                 all_six_predict_mirror=all(row["heldout_energy_reduction"] >= .10 for row in cells),
                 displaced_mirrors=bool(abs(b) >= 2 * max(row["magnitude"] for row in sides)))
    return dict(**report, cells=cells, gates=gates, qualified=all(gates.values()))


def raw(path):
    if path.suffix == ".cf32":
        rate = 12000
        signal = np.memmap(path, dtype="<c8", mode="r")
        count = len(signal)
    else:
        info = sf.info(path)
        assert info.channels == 2
        rate, count = info.samplerate, info.frames
    total = count // (2 * rate)
    indexes = np.unique(np.linspace(0, total - 1, min(128, total)).round().astype(int))

    def batches():
        if path.suffix == ".cf32":
            for i in indexes:
                yield i, signal[2 * rate * i:2 * rate * (i + 1)].astype("complex128")
        else:
            with sf.SoundFile(path) as src:
                for i in indexes:
                    src.seek(int(i * 2 * rate))
                    samples = src.read(2 * rate, dtype="float64")
                    yield i, samples[:, 0] + 1j * samples[:, 1]

    return rate, count, batches()


def inventory():
    for name in ("original-3205", "original-6140", "member"):
        source = Path(read(NARROW / name / "radio/report.json")["source"])
        yield name, source, read(NARROW / name / "report.json")["iq_sha256"]
    for name, row in read(TRANSFER / "sources.json").items():
        path = ROOT / row["path"] if row["location"] == "repository" else BASE / "fade-recovery/narrow-lines/transfer/inputs" / name
        yield path.stem, path, row["sha256"]


def main():
    assert sha(HERE / "protocol.md") == PROTOCOL
    evidence = dict(protocol=PROTOCOL, survey_code=sha(Path(__file__)), controls_code=sha(HERE / "controls.py"), controls={}, cases={})
    for name, expected, truth, rate, blocks in control_cases():
        result = evaluate(*observations(rate, blocks))
        assert result["qualified"] == expected, (name, result)
        if expected:
            b = complex(result["coefficient"]["real"], result["coefficient"]["imag"])
            assert abs(b - truth) < .001
        evidence["controls"][name] = dict(expected=expected, measurement=result)
    arrays = {}
    for name, path, pin in inventory():
        assert sha(path) == pin
        rate, count, blocks = raw(path)
        rows, epochs = observations(rate, blocks)
        arrays[name] = rows
        result = evaluate(rows, epochs)
        evidence["cases"][name] = dict(input=pin, frames=count, sample_rate=rate, **result)
        print(name, result["qualified"], result.get("coefficient", {}).get("magnitude"), result.get("gates", result.get("reason")), flush=True)
    np.savez_compressed(HERE / "complex-pilots.npz", **arrays)
    save(HERE / "result.json", dict(**evidence, signed_pilot_projections_sha256=sha(HERE / "complex-pilots.npz")))


if __name__ == "__main__":
    main()
