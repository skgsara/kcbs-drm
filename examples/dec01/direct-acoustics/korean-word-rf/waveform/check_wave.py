"""Independent whole-timeline wire and word-feature check for the authored Seoul assay."""
import argparse
import binascii
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from zipfile import ZipFile

import numpy as np
from scipy.io import wavfile
from scipy.linalg import solve
from scipy.signal import resample_poly


def digest(p):
    with p.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


CLASSES = ('네', '많이', '그', '뭐', '어')
FOLDS = [[f's{s:02}' for s in range(1 + f, 40, 5)] for f in range(2)]
DIRECT = np.arange(33) % 3 != 1
RATE = 16_000
HOP = 320


def verify_wire(directory, stream):
    with np.load(directory / 'rx/native/direct-slots.npz', allow_pickle=False) as z:
        ticks = z['ticks']
        source = (ticks >= 4_500_000) & (ticks < 4_500_600)
        np.testing.assert_array_equal(ticks[source], np.arange(4_500_000, 4_500_600))
        assert z['packet_ok'][source].all()
        octets = z['direct_octets'][source].reshape(-1, 33)
        np.testing.assert_array_equal(z['direct_octet_mask'][source], np.broadcast_to(DIRECT, (600, 20, 33)))
    with np.load(directory / 'rx/native/transport/packets.npz', allow_pickle=False) as z:
        np.testing.assert_array_equal(z['ticks'], ticks)
        assert z['packet_ok'][source].all()
        payload = z['packets'][source]
    packets = np.fromfile(directory / 'rows.bin', np.uint8).reshape(600, 4, 182)
    np.testing.assert_array_equal(packets[:, :, 1:180], payload)
    for packet in packets.reshape(-1, 182):
        assert binascii.crc_hqx(packet[:-2].tobytes(), 65535) ^ 65535 == int.from_bytes(packet[-2:], 'big')
    # Derive the projection directly from public framing positions.
    units = payload.reshape(600, 716)
    for slot in range(20):
        cycle, role = divmod(slot, 4)
        start = 7 + cycle * 131 + role * 33
        mode_offset = 2 + cycle if role == 0 else start - 1
        np.testing.assert_array_equal(octets[slot::20, 0], units[:, mode_offset])
        np.testing.assert_array_equal(octets[slot::20, DIRECT][:, 1:], units[:, start:start+32][:, DIRECT[1:]])
    words = np.fromfile(stream, '<u2').reshape(12000, 266)
    assert np.all(words[:, :2] == [0x6b21, 264])
    values = words[:, 2:].reshape(12000, 33, 8)[:, DIRECT]
    assert np.all((values == 0x7f) | (values == 0x81))
    np.testing.assert_array_equal(np.packbits(values == 0x81, axis=2)[:, :, 0], octets[:, DIRECT])
    return octets.shape[0] * int(DIRECT.sum())


def word_grid(textgrid):
    tiers = re.split(r'item \[\d+\]:', textgrid.decode('utf-16'))
    rows = []
    for t in tiers:
        if 'name = "pWord.ortho."' not in t:
            continue
        for lo, hi, word in re.findall(r'intervals \[\d+\]:\s+xmin = ([.\d]+)\s+xmax = ([.\d]+)\s+text = "([^"]*)"', t):
            if word not in CLASSES:
                continue
            lo, hi = Decimal(lo), Decimal(hi)
            if lo < 0 or hi > 240:
                continue
            start = int((50 * lo - Decimal('1e-8')).to_integral_value(rounding=ROUND_CEILING))
            end = int((50 * hi + Decimal('1e-8')).to_integral_value(rounding=ROUND_FLOOR))
            if end - start >= 6:
                positions = start + ((2*np.arange(6)+1)*(end-start))//12
                rows.append((CLASSES.index(word), positions.tolist(), end-start))
    return rows


def mel_edges():
    m = lambda hz: 2595 * np.log10(1 + hz/700)
    edges = 700 * np.expm1(np.linspace(m(100), m(7600), 34)*np.log(10)/2595)
    f = RATE * np.arange(513)/1024
    return np.array([np.maximum(0, np.minimum((f-left)/(mid-left),(right-f)/(right-mid)))
                     for left, mid, right in zip(edges, edges[1:], edges[2:])])


def acoustic(wave, grid, shift=0):
    raw = resample_poly(wave.astype(np.float64), 1, 2)
    starts = (grid.ravel() * HOP + HOP//2 - HOP) - shift*RATE
    slices = raw[(starts[:, None]+np.arange(2*HOP)) % len(raw)]
    spectrum = np.fft.rfft(slices*np.hanning(2*HOP), n=1024)
    mel = np.log(np.maximum(1e-12, (spectrum.real**2 + spectrum.imag**2) @ mel_edges().T))
    mel -= mel.mean(axis=1)[:, None]
    return mel.astype(np.float32).reshape(-1,6*32)


def ridge(donor, labels, targets):
    # Independently solve weighted, centered ridge including the unpenalized intercept.
    mean, scale = donor.mean(axis=0), np.maximum(.05, donor.std(axis=0))
    x = np.clip((donor-mean)/scale, -6,6)
    y = 2*np.eye(5)[labels] - 1
    weights = len(y)/(5*np.bincount(labels)[labels])
    mx, my = np.average(x, axis=0, weights=weights), np.average(y, axis=0, weights=weights)
    X = (x-mx)*np.sqrt(weights[:,None])
    Y = (y-my)*np.sqrt(weights[:,None])
    w = solve(X.T@X+100*np.eye(x.shape[1]), X.T@Y, assume_a='pos')
    return np.argmax((np.clip((targets-mean)/scale,-6,6)-mx)@w+my, axis=1)


def run(repo, working):
    cache = repo/'work/dec01-iq/seoul-speech'
    previous = json.loads((repo/'examples/dec01/direct-acoustics/vowel-korean/result.json').read_bytes())
    tokens = repo/'work/dec02-spectrum/korean-word-rf/tokens'
    speakers = sum(FOLDS, [])
    assert digest(cache/'label.tgz') == '63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'
    with tarfile.open(cache/'label.tgz') as t, ZipFile(BytesIO(t.extractfile('label-TextGrid.zip').read())) as z:
        grids = {sp:word_grid(z.read(previous['provenance'][sp]['recording']+'.TextGrid')) for sp in speakers}
    all_x, y, rf = {}, [], {}
    montage_source = {}
    for sp in speakers:
        src = cache/'prepared'/sp
        directory = working/sp
        labels, grid, durations = zip(*grids[sp])
        y.extend(labels)
        grid = np.asarray(grid)
        # The independently read annotations, complete frames, and clean audio must agree with the previous study.
        for name in ('input.pcm','speech.192'):
            assert digest(src/name) == previous['provenance'][sp]['files'][name]
        pcm = np.fromfile(src/'input.pcm', '<i2').astype(np.float64)/32768
        reference = acoustic(pcm, grid)
        with np.load(tokens/(sp+'.npz'),allow_pickle=False) as z:
            np.testing.assert_array_equal(grid,z['frames'])
            np.testing.assert_array_equal(labels,z['y'])
            np.testing.assert_array_equal(durations,z['duration'])
            np.testing.assert_allclose(reference.reshape(-1,6,32),z['clean'],atol=3e-6,rtol=0)
        all_x.setdefault('reference', []).append(reference)
        all_x.setdefault('duration', []).append(np.array(durations)[:,None])
        rf[sp] = verify_wire(directory, src/'speech.192')
        render = json.loads((directory/'rx/rendered/render.json').read_bytes())
        assert render['model_sha256'] == '872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30'
        for name in ('ordered','noise'):
            file = directory/'rx/rendered'/(name+'.wav')
            assert digest(file) == render['waveforms'][name]['wave_sha256']
            rate, wave = wavfile.read(file)
            assert rate == 32000 and wave.shape == (7680000,) and wave.dtype == np.float32
            if name == 'ordered':
                median_by_class = {i:np.median([n for speaker in speakers for k, _, n in grids[speaker] if k == i])
                                   for i in range(len(CLASSES))}
                for k, centers, n in grids[sp]:
                    first = centers[0] - n//12
                    rank = (abs(n-median_by_class[k]),sp,first)
                    if k not in montage_source or rank < montage_source[k][0]:
                        montage_source[k] = (rank,wave[640*first:640*(first+n)].copy())
            for shift in (0,20):
                key = name + ('_shift20' if shift else '')
                all_x.setdefault(key, []).append(acoustic(wave,grid,shift))
    all_x = {k:np.vstack(c).astype(np.float64) for k,c in all_x.items()}
    y = np.array(y)
    split = sum(len(grids[sp]) for sp in FOLDS[0])
    lo = np.arange(len(y)) < split
    summary = {}
    for k, a in all_x.items():
        pred = np.zeros_like(y)
        donor = all_x['duration' if k == 'duration' else 'reference']
        for group in (lo,~lo):
            pred[group] = ridge(donor[~group], y[~group], a[group])
        cmat = np.bincount(y*5 + pred,minlength=25).reshape(5,5)
        summary[k] = dict(balanced_accuracy=float(np.mean(cmat.diagonal()/cmat.sum(axis=1))), confusion=cmat.tolist())
    main = json.loads((working/'result.json').read_bytes())
    for k, arm in summary.items():
        reference = main['arms'][k.replace('reference','clean').replace('shift20','shift')]
        assert arm['confusion'] == reference['confusion'] and arm['balanced_accuracy'] == reference['balanced_accuracy']
    clips = []
    for k in range(5):
        if k:
            clips.append(np.zeros(16_000,np.float32))
        clips.append(montage_source[k][1])
    rate, montage = wavfile.read(working/'five-words.wav')
    assert rate == 32_000
    np.testing.assert_array_equal(np.concatenate(clips),montage)
    return dict(main_result_sha256=digest(working/'result.json'), independent_code_sha256=digest(Path(__file__)),
                verified_montage_samples=len(montage), exact_confusion_matrices=len(summary), utterances=len(y), verified_direct_octets=sum(rf.values()), physical_packets=2400*len(rf),
                source_count=len(rf), verified_tokens_by_speaker={k:len(v) for k,v in grids.items()}, arms=summary)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run the independent audit with Python assertions enabled')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('working',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with a.output.open('x') as f:
        json.dump(run(a.repo,a.working), f, indent=2)
        f.write('\n')
