"""Encode MUSDB mixtures and independently label the corresponding studio stems."""
import argparse
from fractions import Fraction
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
BASE = ROOT/'work/dec02-spectrum'
WORK = BASE/'lead-singing'
STEMS = BASE/'music-period-trajectory/performance-stems'
SCRIPTS = ROOT/'scripts'
sys.path.insert(0, str(SCRIPTS))
from kcbs_music_repeat_rate import design
from project_evs_group import DIRECT_COLUMNS

PROTOCOL = 'c029d356cfb51aee72d3e344eee5d8c8aafe0c2e4da843b46440fc29613524a9'
ARCHIVE = '365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3'
ENCODER = '3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def inventory(archive):
    names = sorted(n for n in archive.namelist() if n.endswith('.stem.mp4'))
    artist = lambda n: Path(n).name.split(' - ')[0].strip().casefold()
    test_artists = {artist(n) for n in names if n.startswith('test/')}
    return {sha256(n.encode()).hexdigest()[:16]: n for n in names
            if n.startswith('test/') or (n.startswith('train/') and artist(n) not in test_artists)}


def decode_studio(path, audio, rate):
    data = subprocess.check_output(['ffmpeg', '-nostdin', '-loglevel', 'error', '-i', str(path),
                                    '-map', f'0:a:{audio}', '-af', 'pan=mono|c0=0.5*c0+0.5*c1',
                                    '-ar', str(rate), '-f', 'f32le', '-'])
    return np.frombuffer(data, '<f4')


def encode(mix, ratio, temp):
    data = resample_poly(mix, ratio.denominator, ratio.numerator) if ratio != 1 else mix
    n = len(data)//640
    pcm, stream = temp/'mix.pcm', temp/'mix.g192'
    np.rint(np.clip(data[:n*640]*32768, -32768, 32767)).astype('<i2').tofile(pcm)
    subprocess.run([ROOT/'work/evs_gcc_independent/EVS_cod','-q','-max_band','SWB','13200','32',pcm,stream],
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    symbols = np.fromfile(stream, '<u2').reshape(-1,266)
    assert len(symbols) == n and np.all(symbols[:, :2] == [0x6b21,264])
    words = np.zeros((n, 33), np.uint8)
    direct = symbols[:, 2:][:, np.repeat(DIRECT_COLUMNS,8)]
    assert np.isin(direct, [0x7f,0x81]).all()
    words[:,DIRECT_COLUMNS] = np.packbits(direct == 0x81, axis=1)
    return words


def features(words):
    local, support, allowed = design(words)
    # Leave unsupported TCX bins at zero; attach the explicit support flag.
    # Consecutive quarter-semitone bins are pooled onto the note scale.
    semitones = np.column_stack([allowed[:, i:i+4].mean(axis=1) for i in range(0,allowed.shape[1],4)])
    return np.column_stack((local, semitones*support[:,None], support)).astype(np.float32)


def pitch_targets(path, n):
    pdir = HERE.parent/'period-trajectory/performance-stems'
    sys.path.insert(0,str(pdir))
    from pitches import pitches
    mix = decode_studio(path, 0, 16000)
    return np.stack([pitches(decode_studio(path, ix, 16000), 0, n, role, mix)
                     for ix, role in ((4,'voice'),(2,'bass'))])


def class_targets(f0, rate, n):
    # Word centers on the re-encoded time-scaled audio, nearest studio F0 center.
    orig = np.clip(np.rint((np.arange(n)+.5)*float(rate)-.5).astype(int), 0, f0.shape[1]-1)
    hz = f0[:, orig] * float(rate)
    # 0 denotes unvoiced; other classes count from the registered lower MIDI.
    semitones = np.rint(69 + 12*np.log2(hz/440))
    return np.stack([np.where((v>=low) & (v<=hi), v-low+1, 0)
                     for v,low,hi in zip(semitones, (40,25), (95,84))]).astype(np.int16)


def prepare(stage):
    assert digest(HERE/'protocol.md') == PROTOCOL
    assert digest(STEMS/'controls.zip') == ARCHIVE
    assert digest(ROOT/'work/evs_gcc_independent/EVS_cod') == ENCODER
    WORK.mkdir(exist_ok=True)
    with ZipFile(STEMS/'controls.zip') as archive, TemporaryDirectory() as temp:
        temp = Path(temp)
        inventory_map = inventory(archive)
        save(WORK/'inventory.json', inventory_map)
        for i, (key,name) in enumerate(inventory_map.items()):
            train = name.startswith('train/')
            test_labels = stage == 'test-truth'
            if test_labels and train:
                continue
            shifts = [-2,0,2] if train else [0]
            outputs = [WORK/f'{key}-test-truth.npz'] if test_labels else [WORK/f'{key}_{s}.npz' for s in shifts]
            if all(p.exists() for p in outputs):
                continue
            path = temp/'track.mp4'
            path.write_bytes(archive.read(name))
            mix = decode_studio(path, 0, 32000)
            if train or test_labels:
                f0 = pitch_targets(path, len(mix)//640)
            if test_labels:
                np.savez_compressed(outputs[0], f0=f0)
            else:
                for out, shift in zip(outputs, shifts):
                    ratio = Fraction(2**(shift/12)).limit_denominator(480)
                    words = encode(mix, ratio, temp)
                    data = dict(x=features(words), words=words)
                    if train:
                        data['y'] = class_targets(f0, ratio, len(words))
                    np.savez_compressed(out, **data)
            print(i+1, len(inventory_map), name, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['data','test-truth'])
    args = parser.parse_args()
    prepare(args.stage)
