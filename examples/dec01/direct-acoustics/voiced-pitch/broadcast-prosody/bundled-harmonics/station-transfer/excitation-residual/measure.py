"""Check programme-level information remaining in the literal ACELP excitation field."""
from hashlib import file_digest, sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/receive_drm_iq.py").is_file())
PUBLIC = ROOT / "examples/dec01/direct-acoustics"
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_acoustics import scaled_innovation_energy

PANELS = ((6, 12), (38, 51), (54, 57), (57, 76), (76, 95), (95, 114))
FOLDS = ((0, 1), (2, 3), (4, 5))
BANDS = ((200, 3000), (200, 500), (500, 1000), (1000, 2000), (2000, 3000))
RATE = 32000
WORD = 640
PAD = 20


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def verified_inputs():
    source = json.loads((HERE.parent / "forecasts.json").read_bytes())["native_sources"]["nov28"]
    path = ROOT / source["inputs"]["direct"]["path"]
    station = ROOT / "work/dec02-spectrum/broadcast-prosody/bundled-harmonics/station-transfer/nov28.wav"
    assert digest(path) == source["inputs"]["direct"]["sha256"]
    assert digest(station) == source["signed_wav_sha256"]
    rate, pcm = wavfile.read(station)
    assert rate == RATE and sha256(pcm.astype("<i2").tobytes()).hexdigest() == source["arms"]["received"]["pcm"]
    first = source["inputs"]["first"]
    with np.load(path, allow_pickle=False) as f:
        coords = (20*f["ticks"].astype("i8")[:, None] + np.arange(20) - first).ravel()
        words = f["direct_octets"].reshape(-1, 33)
        mask = f["direct_octet_mask"].reshape(-1, 33)
    _, energy = scaled_innovation_energy(words, mask)
    good = (coords >= 0) & (coords < len(pcm)//WORD) & np.isfinite(energy)
    field = np.full(len(pcm)//WORD, np.nan)
    mode = np.full(len(field), -1)
    field[coords[good]] = energy[good]
    mode[coords[good]] = words[good, 0] >> 2
    assert set(mode[mode >= 0]) == {0x14, 0x16}
    location = PUBLIC / "simulcast-validation/sideband-reference/listening/compare.py"
    spec = spec_from_file_location("signed_station_energy_common_clock", location)
    am = module_from_spec(spec)
    spec.loader.exec_module(am)
    return pcm, field, mode, am, source


def levels(pcm):
    out = []
    for lo, hi in BANDS:
        filtered = sosfiltfilt(butter(5, (lo, hi), fs=RATE, btype="bandpass", output="sos"), pcm)
        energy = np.mean(filtered.reshape(-1, WORD)**2, axis=1)
        out.append(10*np.log10(np.maximum(1e-24, energy)))
    return np.column_stack(out)


def center(matrix, mode):
    result = matrix.copy()
    for code in np.unique(mode):
        select = mode == code
        result[select] -= np.mean(matrix[select], axis=0)
    return result


def make_panel(a, b, pcm, field, mode, am, refs):
    start, stop = 50*a, 50*b
    coords = np.arange(start+10, stop-10)
    coords = coords[np.isfinite(field[coords])]
    code = mode[coords]
    begin, end = start-PAD, stop+PAD
    current = levels(pcm[begin*WORD:end*WORD].astype(float))
    ix = coords - begin
    design = np.column_stack([current[ix + offset] for offset in (-2, -1, 0, 1, 2)] +
                             [uniform_filter1d(current, 11, axis=0)[ix]])
    targets = []
    for name in ("upper", "lower"):
        aligned = am.aligned(refs[name], begin/50, (end-begin)*WORD)
        targets.append(center(levels(aligned)[ix], code))
    return dict(time=coords/50, mode=code, x=center(design, code), e=center(field[coords], code),
                y=np.column_stack(targets))


def regression(x, y, test):
    scale = x.std(axis=0)
    use = scale > 1e-8
    scaled = x[:, use] / scale[use]
    prediction = np.linalg.solve(scaled.T @ scaled + .01*len(x)*np.eye(sum(use)), scaled.T @ y)
    return (test[:, use] / scale[use]) @ prediction


def correlations(energy, targets):
    centered = targets - targets.mean(axis=0)
    field = energy-energy.mean()
    return (field @ centered) / (np.linalg.norm(field)*np.linalg.norm(centered, axis=0))


def evaluate(test, training):
    x, e, y = (np.concatenate([t[key] for t in training]) for key in ("x", "e", "y"))
    design, field, target, code = (test[k] for k in ("x", "e", "y", "mode"))
    base = regression(x, y, design)
    residual = field-regression(x, e, design)
    extended = regression(np.column_stack((x, e)), y, np.column_stack((design, field)))
    errors = target-base
    marginal = correlations(field, target)
    conditional = correlations(residual, errors)
    controls = []
    for frac in np.linspace(.05, .95, 199):
        shifted = residual.copy()
        for mode in np.unique(code):
            hit = code == mode
            shifted[hit] = np.roll(residual[hit], max(1, int(round(frac*sum(hit)))))
        controls.append(correlations(shifted, errors))
    controls = np.asarray(controls)
    mse = (errors**2).mean(axis=0)
    extra_mse = ((target-extended)**2).mean(axis=0)
    improvement = 1-extra_mse/mse
    result = dict(words=len(code), generic=int(sum(code==0x14)), voiced=int(sum(code==0x16)))
    for side, offset in (("upper", 0), ("lower", len(BANDS))):
        result[side] = {}
        maxima = np.max(controls[:, offset+1:offset+len(BANDS)], axis=1)
        for col, (lo, hi) in enumerate(BANDS):
            idx = offset+col
            gate = np.quantile(maxima if col else controls[:, idx], .99)
            result[side][f"{lo}-{hi}"] = dict(
                marginal_r=float(marginal[idx]), conditional_r=float(conditional[idx]),
                relative_mse_reduction=float(improvement[idx]), old_mse=float(mse[idx]),
                new_mse=float(extra_mse[idx]), rotated_q99=float(np.quantile(controls[:, idx], .99)),
                gate_q99=float(gate), passed_primary=bool(conditional[idx]>=.15 and
                    conditional[idx]>gate and improvement[idx]>=.02))
    return result


def main():
    pcm, field, mode, am, source = verified_inputs()
    refs = am.sidebands()
    panels = [make_panel(a,b,pcm,field,mode,am,refs) for a,b in PANELS]
    results = {}
    for held in FOLDS:
        train = []
        for index, row in enumerate(panels):
            if index in held:
                continue
            keep = np.ones(len(row["time"]), bool)
            for excluded in held:
                a, b = PANELS[excluded]
                keep &= (row["time"] < a-.5) | (row["time"] > b+.5)
            train.append({k:v[keep] for k,v in row.items()})
        for index in held:
            a,b = PANELS[index]
            results[f"{a}-{b}"] = evaluate(panels[index], train)
    gates = {}
    for low, high in BANDS:
        band = f"{low}-{high}"
        sides = {}
        for side in ("upper", "lower"):
            rows = [r[side][band] for r in results.values()]
            pos = sum(r["relative_mse_reduction"]>0 for r in rows)
            passed = all(results[key][side][band]["passed_primary"] for key in ("57-76","95-114"))
            sides[side] = dict(positive_windows=pos, passed=bool(pos>=4 and passed))
        gates[band] = dict(sides=sides, passed=all(s["passed"] for s in sides.values()))
    output = dict(protocol=digest(HERE/"protocol.md"), code=digest(Path(__file__)),
        source=source["inputs"]["direct"], station=source["signed_wav_sha256"], am_iq=am.am.IQ,
        am_clock_witness=am.REFERENCE_PIN, core_source=digest(ROOT/"scripts/evs_direct_acoustics.py"),
        panels=results, gates=gates)
    (HERE/"results.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    print(gates)


if __name__ == "__main__":
    main()
