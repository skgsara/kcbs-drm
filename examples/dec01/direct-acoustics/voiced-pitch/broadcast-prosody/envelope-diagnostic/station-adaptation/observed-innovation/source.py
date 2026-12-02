"""Reproduce the seven donors and nine station holds with small per-clip files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
STATION = HERE.parent
sys.path.insert(0, str(STATION))
from prepare import prepare, state, rawhash, OUT
from screen import digest, save
from freeze_station import adjusted

WORK = OUT / "observed-innovation"
PIN = "cab02d91c71912edc6b42d141641fb13c2c8ad0834f8cd75e89326c873d61cde"


def read(path):
    return json.loads(path.read_bytes())


def cases():
    accepted = {r['source']: r for r in read(STATION / 'training.json')['examples']}
    original = read(STATION / 'screen.json')['selected']
    fresh = read(STATION / 'expanded-corpus/screen.json')['selected']
    training = [r for r in original if r['pcm'] in accepted]
    holds = [r for r in original + fresh if r['role'] != 'train']
    assert len(training) == 7 and len(holds) == 9 and len({r['pcm'] for r in training + holds}) == 16
    return training, holds, accepted


def prepare_all():
    assert digest(HERE / 'protocol.md') == PIN
    WORK.mkdir(exist_ok=True)
    training, holds, known = cases()
    props = state()
    sources = {}
    for row in training + holds:
        key = row['pcm']
        dest = WORK / key
        if not dest.is_dir():
            with TemporaryDirectory(dir=WORK) as scratch:
                tmp = Path(scratch)
                rec, proof = prepare(row, tmp, props)
                if key in known:
                    assert known[key] == proof
                station, _ = adjusted(rec['x'], rec['active'], rec['pitch'], rec['carrier'], 'received')
                data = tmp / 'cache'; data.mkdir()
                shutil.copyfile(tmp / 'direct.npz', data / 'direct.npz')
                for name, arr in (('station', station), ('carrier', rec['carrier']), ('stock', rec['stock'])):
                    sf.write(data / (name + '.flac'), arr, 32000, subtype='PCM_16')
                proof['station'] = rawhash(station)
                save(data / 'meta.json', proof)
                data.rename(dest)
        proof = read(dest / 'meta.json')
        assert proof['source'] == key
        sources[key] = proof
        print('prepared', row['role'], row['t'], flush=True)
    save(HERE / 'sources.json', dict(protocol=PIN, generator=digest(Path(__file__)), cases=sources))


if __name__ == '__main__':
    prepare_all()
