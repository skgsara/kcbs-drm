"""Names, integrity commitments and serialized inputs for the music envelope study."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
AC = HERE.parent
ROOT = AC.parents[2]
SPECTRUM = ROOT / 'work/dec02-spectrum'
WORK = SPECTRUM / 'music-donor-spectrum'
PRIOR = SPECTRUM / 'music-waveform-training'
MONTAGE = SPECTRUM / 'programme-selection/source-trained/controls'
PROTOCOL = 'c5046038725b6ad7cb9f85b367fd17edf3dd554bacb26a19c2db277f87055443'
A1 = ('librosa-brahms', 'librosa-fishin', 'librosa-vibeace')
EXTRA = ('choice', 'trumpet', 'drese', 'choir')
ALL = A1 + EXTRA
TEST = A1 + ('3205', '6140', 'montage-a', 'montage-b')
VISIBLE = np.arange(33) % 3 != 1
sys.path[:0] = [str(AC / 'programme-selection/source-trained'), str(AC / 'music-error-budget'), str(ROOT / 'scripts')]
import classifier
import estimator as old
import kcbs_music_waveform as released


def digest(path):
    with path.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Unexpected checksum for {path}')
    return path


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    body = json.dumps(data, indent=2, allow_nan=False) + '\n'
    if path.exists():
        if path.read_text() != body:
            raise ValueError(f'Existing receipt differs at {path}')
    else:
        with path.open('x') as handle:
            handle.write(body)


def registrations():
    checked(HERE / 'protocol.md', PROTOCOL)
    checked(Path(classifier.__file__), '9e0402030219b92ba317d9adbcfce81288748a15c6899a4bb6e666988d95544a')
    checked(Path(released.__file__), 'e31a122b3ea463a52fb5fedcbdab13fd9f9d4bb4e1e4da614669520ef79fd19e')
    checked(Path(old.__file__), '64b1440b01f54a1d41b01b40979b3f4477a4ba72bfce2a8b5c98cc662822480b')
    return read(checked(AC / 'programme-selection/source-trained/fit.json', '5a06efc352da6cbf39e4ad360f4a5137b3022eefc312ff3e01196a59ae427035'))
