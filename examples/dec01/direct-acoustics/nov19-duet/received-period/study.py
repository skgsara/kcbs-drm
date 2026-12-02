"""Shared clocks, pins and signal measures for the two November 19 IQ runs."""
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'nov19-received-period'
MUSIC = HERE.parents[1] / 'music-pitch/period-trajectory'
ALBUM = FIELD / 'music-period-trajectory/album-acoustics'
PROTO = '29feeb0d694c7e483b68f43581728b67b20219220a293d5307939b52791ccc7b'
RECORDS = ('170940', '173139')
HASHES = {'170940': '75df792989414ef83c473c39894dd878194af8659cf8e9f8703cb7143080b2d4',
          '173139': 'f2f124facfc0b8d73e342851eb90021bdcae87f76e1a674bd3d06871c683b1fc'}
ARCHIVE = {'170940': ('longing', 'moranbong-band-longing-is-my-happiness', 25558266,
                      '1ba7b266396c8fbd9444655c27c26183d79f0a97'),
           '173139': ('mother', 'moranbong-band-mothers-voice', 28065790,
                      'a7362c4c919f668fb0c2757dd652aeb1a93ea234')}


def digest(p, method='sha256'):
    with p.open('rb') as f:
        return file_digest(f, method).hexdigest()


def checked(p, pin, method='sha256'):
    if digest(p, method) != pin:
        raise ValueError(f'Different {method} for {p}')
    return p


def read(p):
    return json.loads(p.read_bytes())


def save(p, r):
    with p.open('x') as f:
        json.dump(r, f, indent=2, allow_nan=False)
        f.write('\n')


checked(HERE / 'protocol.md', PROTO)
spec = spec_from_file_location('published_album_rhythm', MUSIC / 'album-acoustics/score.py')
acoustic = module_from_spec(spec)
spec.loader.exec_module(acoustic)
