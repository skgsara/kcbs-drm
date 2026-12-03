#!/usr/bin/env python3
"""Rebuild one session-M 6122 kHz recording and write its 6100 kHz AM channel, centred, as a 48 kHz
stereo I/Q WAV for examples/dec03/capture/am_envelope.py.

    python -I -B examples/dec03/sessM-desc/am_channel.py RECORDING OUT_DIR

RECORDING is a data-branch path such as session-M/7l4iou-6122-20261128T202715Z. OUT_DIR must not exist.
The data branch is read at the commit pinned by examples/dec03/carousel-v1 (871ff9c5...) from a dedicated
bare blob-less clone in OUT_DIR/src.git, which is deleted at the end. Part and PCM hashes are checked as
in the branch's restore.py. The AM carrier sits at -22 kHz from the 6122 kHz centre; the output is the
recording multiplied by exp(+2j*pi*22000*n/48000), sample 0 = recording sample 0 (no filtering here;
am_envelope.py decimates and filters).
"""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

ROOT = Path.cwd()
BRANCH = 'data-nov29-prospective-iq'
DATA_COMMIT = '871ff9c5b50f9545cc5924e533ca8d1601ec7478'
SHIFT_HZ = 22000


def main():
    rec, out = sys.argv[1], Path(sys.argv[2])
    if not rec.startswith('session-M/') or '-6122-' not in rec:
        raise SystemExit('session-M 6122 kHz recordings only')
    out.mkdir(parents=True, exist_ok=False)
    src = out/'src.git'
    url = subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], check=True,
                         capture_output=True, text=True).stdout.strip()
    subprocess.run(['git', 'clone', '--bare', '--filter=blob:none', '--no-tags', '--single-branch',
                    '--branch', BRANCH, url, str(src)], check=True, capture_output=True)

    def show(path, dest):
        r = subprocess.run(['git', '--git-dir', str(src), 'show', f'{DATA_COMMIT}:{path}'], capture_output=True)
        if r.returncode:
            raise SystemExit(f'git show {path}: {r.stderr.decode()[-500:]}')
        Path(dest).write_bytes(r.stdout)
        return r.stdout

    dl = out/'dl'
    dl.mkdir()
    parts = json.loads(show(f'{rec}/parts.json', dl/'parts.json'))
    receipt = json.loads(show(f'{rec}/receipt.json', dl/'receipt.json'))
    pcm, n = sha256(), 0
    with sf.SoundFile(str(out/'am-48k.wav'), 'w', 48000, 2, 'FLOAT', format='RF64') as dst:
        for part in parts['parts']:
            path = dl/part['file']
            show(f'{rec}/{part["file"]}', path)
            if sha256(path.read_bytes()).hexdigest() != part['sha256'] or n != part['first_sample_pair']:
                raise SystemExit(f'digest or order mismatch at {part["file"]}')
            with sf.SoundFile(str(path)) as f:
                for block in f.blocks(blocksize=480000, dtype='int16'):
                    pcm.update(block.astype('<i2', copy=False).tobytes())
                    x = (block[:, 0] + 1j*block[:, 1]).astype(np.complex128)/32768
                    x *= np.exp(2j*np.pi*SHIFT_HZ*(n + np.arange(len(x)))/48000)
                    dst.write(np.stack([x.real, x.imag], 1).astype(np.float32))
                    n += len(x)
            path.unlink()
    if n != receipt['sample_pairs'] or pcm.hexdigest() != receipt['iq_pcm_sha256']:
        raise SystemExit('reassembled PCM differs from the recorder receipt')
    shutil.rmtree(src)
    print(json.dumps(dict(recording=rec, data_commit=DATA_COMMIT, sample_pairs=n, iq_pcm_sha256=pcm.hexdigest(),
                          shift_hz=SHIFT_HZ, out=str(out/'am-48k.wav'))))


if __name__ == '__main__':
    main()
