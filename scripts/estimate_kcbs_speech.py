"""Render a speech-trained waveform estimate on the received KCBS counter timeline."""
import argparse
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
import wave

import numpy as np

from project_evs_group import DIRECT_COLUMNS as DIRECT

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'models/received-speech-v1.npz'
MODEL_SHA = '70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e'
WAVEFORM_MODEL = ROOT / 'models/received-waveform-speech-v1.npz'
SAMPLES_PER_WORD = 640
RATE = 32000


def digest(path):
    with path.open('rb') as f:
        h = sha256()
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
        return h.hexdigest()


def observed(projection):
    with np.load(projection, allow_pickle=False) as z:
        ticks, words, mask = (z[key] for key in ('ticks', 'direct_octets', 'direct_octet_mask'))
    if (ticks.ndim != 1 or ticks.dtype.kind not in 'iu' or np.any(ticks < 0)
            or np.any(ticks > 3 * 0xffffffff + 2) or np.any(ticks[1:] <= ticks[:-1])
            or words.dtype != np.uint8 or words.shape != (len(ticks), 20, 33)
            or mask.dtype != bool or mask.shape != words.shape or mask[:, :, ~DIRECT].any()):
        raise ValueError('invalid KCBS direct-slot projection')
    row, slot = np.nonzero(mask[:, :, DIRECT].all(axis=2))
    return ticks[row].astype(np.int64) * 20 + slot, np.where(DIRECT, words[row, slot], np.uint8(0))


def write_run(stream, words, predict, onset_counts=None):
    """Limit working memory on long captures, keeping one second of context at internal cuts."""
    saturated = 0
    for start in range(0, len(words), 6000):
        stop = min(start + 6000, len(words))
        left, right = max(start - 50, 0), min(stop + 50, len(words))
        context = words[left:right]
        if onset_counts is None:
            raw, audit = predict(context, MODEL)
        else:
            from kcbs_glottal_waveform import ordered_onsets
            raw, audit, bands = predict(context, MODEL, return_bands=True)
        if raw.shape != ((right - left) * SAMPLES_PER_WORD,):
            raise ValueError('speech estimator returned a different sample grid')
        owned = slice((start - left) * SAMPLES_PER_WORD, (stop - left) * SAMPLES_PER_WORD)
        sample = (raw[owned] if onset_counts is None else raw) * audit['gain']
        if not np.isfinite(sample).all():
            raise ValueError('nonfinite speech estimate')
        rounded = np.rint(sample)
        clipped = np.abs(rounded) > 32767
        pcm = np.clip(rounded, -32767, 32767).astype('<i2')
        if onset_counts is not None:
            baseline = pcm
            pcm = baseline[owned].copy()
            clipped = clipped[owned]
            for row, onset in ordered_onsets(context, bands, baseline):
                if start <= left + row < stop:
                    offset = (left + row - start) * SAMPLES_PER_WORD
                    span = slice(offset, offset + len(onset))
                    onset_clipped = np.abs(onset) > 32767
                    pcm[span] = np.clip(onset, -32767, 32767).astype('<i2')
                    clipped[span] |= onset_clipped
                    onset_counts['glottal_onset_slots'] += 1
                    onset_counts['glottal_saturated_samples'] += int(onset_clipped.sum())
        saturated += int(clipped.sum())
        stream.writeframesraw(pcm.tobytes())
    return saturated


def render(projection, out, predict, *, glottal_onsets=False, waveform_profile_sha256=None):
    coordinates, words = observed(projection)
    out.mkdir(parents=True, exist_ok=False)
    info = dict(status='estimated' if len(words) else 'no_complete_direct_projections',
                model_sha256=MODEL_SHA, projection_sha256=digest(projection), rate_hz=RATE,
                received_slots=len(words), estimated_samples=len(words) * SAMPLES_PER_WORD,
                silence_samples=0, saturated_samples=0, files=[])
    if glottal_onsets:
        info.update(glottal_onset_slots=0, glottal_saturated_samples=0, glottal_span_samples=256)
    if waveform_profile_sha256 is not None:
        info['waveform_profile_sha256'] = waveform_profile_sha256
    if len(words):
        # Keep ordinary reception gaps audible as silence. Split discontinuities and limit WAV size.
        file_slot = (coordinates - coordinates[0]) // (30 * 60 * 50)
        splits = np.flatnonzero((np.diff(coordinates) > 30 * 50) | (np.diff(file_slot) != 0)) + 1
        for file_number, slots in enumerate(np.split(np.arange(len(words)), splits), 1):
            name = f'estimate-{file_number:03}.wav'
            start, end = int(coordinates[slots[0]]), int(coordinates[slots[-1]]) + 1
            spans = []
            onset_counts = dict(glottal_onset_slots=0, glottal_saturated_samples=0) if glottal_onsets else None
            silence = saturated = 0
            previous = start
            with wave.open(str(out / name), 'wb') as dest:
                dest.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
                for run in np.split(slots, np.flatnonzero(np.diff(coordinates[slots]) != 1) + 1):
                    first = int(coordinates[run[0]])
                    gap = (first - previous) * SAMPLES_PER_WORD
                    if gap:
                        dest.writeframesraw(bytes(2 * gap))
                    silence += gap
                    saturated += write_run(dest, words[run], predict, onset_counts)
                    spans.append([first - start, len(run)])
                    previous = first + len(run)
            info['files'].append(dict(file=name, sha256=digest(out / name), first_native_tick=start // 20,
                                      first_slot=start % 20, timeline_slots=end - start,
                                      received_ranges=spans, silence_samples=silence, saturated_samples=saturated))
            if onset_counts is not None:
                info['files'][-1].update(onset_counts)
                for key, count in onset_counts.items():
                    info[key] += count
            info['silence_samples'] += silence
            info['saturated_samples'] += saturated
    with (out / 'report.json').open('x') as f:
        json.dump(info, f, indent=2, allow_nan=False)
        f.write('\n')
    return info


def load_waveform_profile():
    receipt = json.loads(WAVEFORM_MODEL.with_suffix('.json').read_bytes())
    fingerprint = digest(WAVEFORM_MODEL)
    if fingerprint != receipt['sha256'] or receipt['parent_sha256'] != MODEL_SHA:
        raise ValueError('unexpected waveform estimator coefficients')
    with np.load(WAVEFORM_MODEL, allow_pickle=False) as archive:
        metadata = json.loads(str(archive['metadata']))
        if (metadata['format'] != 'kcbs-waveform-speech-v1' or metadata['parent_sha256'] != MODEL_SHA
                or metadata['gain'] != receipt['gain']):
            raise ValueError('waveform estimator has a different format, base or gain')
        profile = {k:archive[k] for k in archive.files if k != 'metadata'}
    profile['gain'] = metadata['gain']
    return profile, fingerprint


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('projection', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--glottal-onsets', action='store_true', help='use directly observed EVS transition impulses')
    p.add_argument('--waveform-speech', action='store_true', help='use the waveform-trained low-frequency speech estimator')
    args = p.parse_args()
    if digest(MODEL) != MODEL_SHA:
        raise ValueError('bundled speech estimator coefficients differ from the validated model')
    sys.path.insert(0, str(ROOT / 'examples/dec01/direct-acoustics/intelligibility-training'))
    from receiver import estimate
    from threadpoolctl import threadpool_limits
    estimator, fingerprint = estimate, None
    if args.waveform_speech:
        profile, fingerprint = load_waveform_profile()
        estimator = partial(estimate, spectrum_profile=profile)
    with threadpool_limits(limits=1):
        render(args.projection, args.out, estimator, glottal_onsets=args.glottal_onsets,
               waveform_profile_sha256=fingerprint)


if __name__ == '__main__':
    main()
