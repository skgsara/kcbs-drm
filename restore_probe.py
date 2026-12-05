"""Rebuild the December 4 streams probe directory from the data branch data-dec04-streams and verify it.

Usage, from the data branch root:  python restore_probe.py OUT
OUT must not exist. Writes OUT/keyed/<recording>/ (keyed.wav and the packed files), OUT/amwav/ (WAV and JSON),
OUT/streams/ (copied), every receipt as OUT/iq/<recording>.wav.json, and OUT/iq/<recording>.wav with
.wav.timing.csv beside it for the packed I/Q: the layout of work/streams/probe-2000/ that
examples/dec04/streams/analyse_probe.py, session_search.py, drm_lag_cluster.py and the probe-2000/checks/
scripts read. Every WAV's PCM SHA-256 and frame count is checked against flac.json, and
every I/Q WAV against its recorder receipt (by restore.py). Requires the Python SoundFile package.
"""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from restore import restore  # noqa: E402


def pcm_digest(path):
    h, n = sha256(), 0
    with sf.SoundFile(str(path)) as f:
        rate, ch = f.samplerate, f.channels
        for b in f.blocks(blocksize=1 << 18, dtype='int16', always_2d=True):
            h.update(b.astype('<i2', copy=False).tobytes())
            n += len(b)
    return dict(rate=rate, channels=ch, frames=n, pcm_sha256=h.hexdigest())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', help='new directory')
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=False)
    flac = json.loads((HERE/'flac.json').read_text())
    for rel, meta in sorted(flac.items()):
        src, dst = HERE/rel, (out/rel).with_suffix('.wav')
        x, rate = sf.read(str(src), dtype='int16', always_2d=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(dst), x, rate, subtype='PCM_16', format='WAV')
        if pcm_digest(dst) != meta:
            raise SystemExit(f'{dst}: PCM differs from flac.json')
    for p in sorted((HERE/'keyed').rglob('*')):
        if p.is_file() and p.suffix != '.flac':
            (out/p.relative_to(HERE)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, out/p.relative_to(HERE))
    for p in sorted((HERE/'amwav').glob('*.json')):
        shutil.copy2(p, out/'amwav'/p.name)
    shutil.copytree(HERE/'streams', out/'streams')
    (out/'iq').mkdir()
    for rj in sorted((HERE/'iq-receipts').glob('*.wav.json')):
        shutil.copy2(rj, out/'iq'/rj.name)
    for d in sorted(p for p in (HERE/'iq').iterdir() if p.is_dir()):
        wav = out/'iq'/f'{d.name}.wav'
        restore(d, wav)
        shutil.copy2(d/'receipt.json', f'{wav}.json')
        if (d/'timing.csv.gz').exists():
            with gzip.open(d/'timing.csv.gz', 'rb') as g, open(f'{wav}.timing.csv', 'wb') as f:
                shutil.copyfileobj(g, f)
    print(json.dumps(dict(restored=str(out), audio=len(flac),
                          iq=len([p for p in (out/'iq').glob('*.wav')]))))


if __name__ == '__main__':
    main()
