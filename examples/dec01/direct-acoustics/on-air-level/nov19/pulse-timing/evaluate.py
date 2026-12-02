"""Test signed ACELP pulse synchrony through stock synthesis, erasure and MP3 coding."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter, resample_poly

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
ROOT = ACOUSTICS.parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ACOUSTICS / 'on-air-music-quality'))
from predict import DONORS, digest, model
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from receiver_acelp_layout import core_field_words

NOMINATED = 2597316839
SECTIONS = (((0, 825600),), ((825600, 908800), (1107200, 1651200)), ((908800, 937600), (1078400, 1107200)))
SHIFTS = np.arange(-50, 51)
DELAYS = np.arange(-128, 129)
SIZES = (9, 11, 25)
BIN = ROOT / 'work/evs_gcc_independent'


def stock_pulses(stream):
    rows = np.fromfile(stream, '<u2').reshape(-1, 266)
    if not np.all(rows[:, :2] == [0x6b21, 264]):
        raise ValueError('expected continuous public development frames')
    visible = np.arange(33) % 3 != 1
    words = np.zeros((len(rows), 33), np.uint8)
    words[:, visible] = np.packbits(rows[:, 2:][:, np.repeat(visible, 8)] == 0x81, axis=1)
    mask = np.broadcast_to(visible, words.shape)
    values, known = partial_fixed_codebook_pulses(core_field_words(words, mask), mask)
    pulses = np.where(known, values, 0).reshape(-1, 256)
    frames = np.flatnonzero(pulses.any(axis=1))
    frames = frames[(frames > 51) & (frames < len(rows) - 51)]
    return rows, frames, pulses[frames]


def execute(command):
    return subprocess.run(command, check=True, capture_output=True).stdout


def read_reference(mp3):
    pcm = np.frombuffer(execute(['ffmpeg', '-v', 'error', '-nostdin', '-i', mp3,
                                '-ar', '16000', '-ac', '1', '-f', 's16le', 'pipe:1']), '<i2')
    audio = pcm.astype(float)
    return lfilter([1., -.9], [1.], resample_poly(audio, 4, 5))


def roundtrip(folder, stream, size):
    raw, mp3 = folder / 'stock.pcm', folder / 'encoded.mp3'
    execute([BIN / 'EVS_dec', '-q', '16', stream, raw])
    execute(['ffmpeg', '-y', '-nostdin', '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1',
             '-i', raw, '-threads', '1', '-c:a', 'libmp3lame', '-b:a', '96k', mp3])
    reference = read_reference(mp3)
    if len(reference) != size * 256:
        raise ValueError('reference roundtrip changed the sample extent')
    return reference


def correlations(frames, pulses, reference, offsets):
    windows = np.lib.stride_tricks.sliding_window_view(reference, 256)
    pulses = pulses.astype(np.float64)
    pulse_norm = np.linalg.norm(pulses, axis=1)
    out = np.zeros((len(frames), len(offsets)))
    for i, offset in enumerate(offsets):
        blocks = windows[frames * 256 + offset]
        norm = pulse_norm * np.linalg.norm(blocks, axis=1)
        out[:, i] = np.divide(np.einsum('ij,ij->i', pulses, blocks), norm,
                              out=np.zeros_like(norm), where=norm > 0)
    return out


def calibrate(folder, speech):
    pins = json.loads((ACOUSTICS / 'issue4-acelp/result.json').read_bytes())['sources']
    sources, curves = [], []
    for entry in pins:
        stream = speech / entry['name'] / 'speech.192'
        if digest(stream) != entry['stream_sha256']:
            raise ValueError('open speech bitstream hash differs')
        rows, frames, pulses = stock_pulses(stream)
        ref = roundtrip(folder, stream, len(rows))
        sources.append((entry['name'], frames, pulses, ref))
        curves.append(correlations(frames, pulses, ref, DELAYS).mean(0))
    curves = np.array(curves)
    def peak(curve):
        i = np.argmax(abs(curve))
        return int(DELAYS[i]), int(np.sign(curve[i]))
    checks = {}
    for i, (name, frames, pulses, ref) in enumerate(sources):
        offset, sign = peak(np.delete(curves, i, axis=0).mean(axis=0))
        scores = sign * correlations(frames, pulses, ref, offset + 256 * SHIFTS).mean(0)
        checks[name] = dict(words=len(frames), donor_offset=offset, donor_sign=sign,
                            aligned=float(scores[50]), largest_wrong=float(np.delete(scores, 50).max()),
                            unique_best=bool(scores[50] > np.delete(scores, 50).max()))
    return peak(curves.mean(0)), checks


def music_controls(folder, cache, offset, sign):
    records = {}
    for index, (name, filename) in enumerate(DONORS):
        target = folder / name
        target.mkdir()
        source = cache / 'sources' / name / filename
        pin = json.loads((cache / (name + '.json')).read_bytes())
        if digest(source) != pin['input_sha256']:
            raise ValueError('unexpected music source')
        stream = model.envelope.create_stream(source, 90, BIN / 'EVS_cod', target)
        if digest(stream) != pin['encoder_stream_sha256']:
            raise ValueError('unexpected development encoding')
        rows, frames, pulses = stock_pulses(stream)
        record = dict(frames=len(rows), eligible=len(frames), stream_sha256=digest(stream), arms={})
        records[name] = record
        rng = np.random.default_rng([20261202, 719, index])
        draws = {n: [rng.choice(len(frames), n, replace=False) for _ in range(64)]
                 for n in SIZES if len(frames) >= n}
        loss = target / 'loss.192'
        erased = rng.random(len(rows)) < .5
        erasure = np.array([0x6b20, 0], '<u2').tobytes()
        with loss.open('xb') as f:
            for row, omit in zip(rows, erased, strict=True):
                f.write(erasure if omit else row.tobytes())
        for key, path in [('intact', stream), ('half_erased', loss)]:
            ref = roundtrip(target, path, len(rows))
            scores = sign * correlations(frames, pulses, ref, offset + SHIFTS * 256)
            by_size = {}
            for n, trials in draws.items():
                results = np.array([scores[ix].mean(axis=0) for ix in trials])
                margins = results[:, 50] - np.delete(results, 50, axis=1).max(axis=1)
                by_size[str(n)] = dict(correct=int(np.sum(margins > 0)), trials=len(trials),
                                       median_margin=float(np.median(margins)))
            record['arms'][key] = by_size
    return records


def radio_subset(projection):
    with np.load(projection, allow_pickle=False) as z:
        complete_coords = z['ticks'].astype(np.int64) * 20 + z['slots']
        partial_coords = z['partial_ticks'].astype(np.int64) * 20 + z['partial_slots']
        coords = np.union1d(complete_coords, partial_coords)
        pulses = np.zeros((len(coords), 256), np.int8)
        pulses[np.searchsorted(coords, complete_coords)] = z['pulses'].reshape(-1, 256)
        partial = np.zeros((len(partial_coords), 256), np.int8)
        partial.ravel()[z['partial_nonzero_flat_indices']] = z['partial_nonzero_values']
        pulses[np.searchsorted(coords, partial_coords)] += partial
    coords -= NOMINATED
    sections = []
    for spans in SECTIONS:
        mask = np.logical_or.reduce([(coords * 320 >= start) & (coords * 320 + 320 <= end) for start, end in spans])
        mask &= pulses.any(axis=1)
        sections.append((coords[mask], pulses[mask]))
    return sections


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--speech', type=Path, default=ROOT / 'work/dec01-iq/issue4-acelp/run1')
    p.add_argument('--music', type=Path, default=model.BASELINE)
    p.add_argument('--projection', type=Path, default=ROOT / 'work/dec02-spectrum/receiver/nov19-windows/diversity/transport/direct-innovation.npz')
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        (offset, sign), speech = calibrate(Path(tmp), args.speech)
        music = music_controls(Path(tmp), args.music, offset, sign) if all(s['unique_best'] for s in speech.values()) else {}
    sections = radio_subset(args.projection)
    qualified = (len(music) == 3 and all(min(r['eligible'] for r in music.values()) >= n and
                 all(c[str(n)]['correct'] / 64 >= .90 for r in music.values() for c in r['arms'].values())
                 for n in SIZES) and all(len(coords) >= 8 for coords, _ in sections))
    radio = dict(nominated_origin=NOMINATED, words_by_section=[len(coords) for coords, _ in sections],
                 projection_sha256=digest(args.projection), historical_audio_opened=qualified)
    if qualified:
        mp3 = ROOT / 'examples/nov19/mothers-voice.mp3'
        if digest(mp3) != 'f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc':
            raise ValueError('historical reference checksum differs')
        ref = read_reference(mp3)
        # Candidate shifts must share the same windows throughout each section.
        curves = []
        for frames, pulses in sections:
            inside = (frames > 51) & (frames < len(ref) // 256 - 51)
            if inside.sum() < 8:
                raise ValueError('insufficient interior radio observations for the full shift grid')
            curves.append(sign * correlations(frames[inside], pulses[inside], ref, offset + 256 * SHIFTS).mean(0))
        radio['best_shifts_frames'] = [int(SHIFTS[np.argmax(c)]) for c in curves]
        radio['nomination_unique_on_all_sections'] = all(bool(c[50] > np.delete(c, 50).max()) for c in curves)
    output = dict(protocol_sha256=digest(HERE / 'protocol.md'), scorer_sha256=digest(Path(__file__)),
                  common_offset_core_samples=offset, common_polarity=sign, speech=speech, music=music, radio=radio)
    with args.output.open('x') as f:
        f.write(json.dumps(output, indent=2, allow_nan=False) + '\n')
