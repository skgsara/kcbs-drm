"""Characterize the spectrum of the pinned native Seoul donor recordings."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import soundfile as sf


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ORIGINAL = ROOT / 'work/dec02-spectrum/speaker-diversity/donors'
REGISTRY = '288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'
METHOD = '10fdd09402b9a5f2c986b775e5107ef479a16e11d39cde53564be55177243265'
RATE, FRAME, HOP = 22050, 706, 353
BANDS = ((100, 4000), (4000, 8000), (8000, 11025))
INTERVALS = ((0, 240), (240, 450), (450, 480))


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Unexpected donor resource: {path}')
    return path


def ratios(energy):
    if not (np.isfinite(energy).all() and (energy > 0).all()):
        raise ValueError('Empty or nonfinite spectrum')
    return dict(mid_vs_low_db=float(10 * np.log10(energy[1] / energy[0])),
                high_vs_low_db=float(10 * np.log10(energy[2] / energy[0])))


def measure(folder):
    checked(HERE / 'donor-band-method.md', METHOD)
    registry = json.loads(checked(folder / 'manifest.json', REGISTRY).read_bytes())
    roster = registry['familiar'] + registry['fresh']
    win = np.hanning(FRAME)
    freq = np.fft.rfftfreq(FRAME, 1 / RATE)
    masks = [(lo <= freq) & (freq < hi) for lo, hi in BANDS]
    rows = {}
    pooled = np.zeros((len(INTERVALS), 3))
    for name in roster:
        base = folder / name
        source = json.loads(checked(base / 'manifest.json', registry['source_manifests'][name]).read_bytes())
        file = checked(base / (source['recording'] + '.flac'), source['source_sha256'])
        records = []
        with sf.SoundFile(file) as original:
            assert (original.samplerate, original.channels, original.subtype) == (RATE, 1, 'PCM_16')
            for i, (start, end) in enumerate(INTERVALS):
                original.seek(start * RATE)
                samples = original.read((end - start) * RATE, dtype='float64')
                windows = np.lib.stride_tricks.sliding_window_view(samples, FRAME)[::HOP]
                energies = np.zeros(3)
                for offset in range(0, len(windows), 320):
                    spectra = np.abs(np.fft.rfft(windows[offset:offset + 320] * win, axis=1)) ** 2
                    energies += [np.sum(spectra[:, use]) for use in masks]
                records.append(dict(source_seconds=[start, end], frames=len(windows), **ratios(energies)))
                pooled[i] += energies
        rows[name] = dict(source_sha256=source['source_sha256'], intervals=records)
    overall = [dict(source_seconds=list(span), **ratios(power)) for span, power in zip(INTERVALS, pooled)]
    return dict(protocol_sha256=METHOD, code_sha256=digest(Path(__file__)), source_registry_sha256=REGISTRY,
                sample_rate=RATE, frame=FRAME, hop=HOP, bands_hz=BANDS, sources=rows,
                pooled_train=ratios(np.sum(pooled[:2], axis=0)), pooled_calibration=ratios(pooled[-1]),
                pooled_intervals=overall)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source', type=Path, default=ORIGINAL)
    args = parser.parse_args()
    result = measure(args.source)
    with args.output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
