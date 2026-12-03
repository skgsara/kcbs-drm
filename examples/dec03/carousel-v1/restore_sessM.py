#!/usr/bin/env python3
"""Restore the session-M recordings tuned to 6122 kHz from branch data-nov29-prospective-iq at a pinned
commit, and cut out the 6140 kHz DRM channel (+18 kHz) at 12 kHz.

    python -I -B examples/dec03/carousel-v1/restore_sessM.py OUT

Run from the repository root. OUT must not exist. Steps:
  - a dedicated bare, blob-less clone of the data branch in OUT/src.git (the main repository's object
    store and fetch settings are not touched); the commit DATA_COMMIT must be present in it;
  - from the branch README's recording table at DATA_COMMIT, rows `session-M/*-6122-*` with at least
    MIN_SECONDS, in start order, labelled seg01, seg02, ...;
  - per row: parts.json, receipt.json and each part-NN.flac via `git show DATA_COMMIT:<path>` into
    OUT/dl/<label>/ (a new directory per recording; read only by json and soundfile); part SHA-256 and
    first sample pair checked against parts.json, reassembled PCM SHA-256 and length against
    receipt.json (the branch's restore.py procedure); OUT/<label>-48k.wav, then
    scripts/extract_iq_channel.py --offset-hz 18000 -> OUT/<label>-12k.wav, whose SHA-256 is recorded;
    the 48 kHz WAV and FLAC parts are deleted;
  - OUT/segments.json maps labels to recordings; OUT/restore_done.json marks a complete restore;
    OUT/src.git is deleted at the end.
Session E is not touched (B0 reserves it for v2's test).
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import wave

import soundfile as sf

ROOT = Path.cwd()
BRANCH = 'data-nov29-prospective-iq'
DATA_COMMIT = '871ff9c5b50f9545cc5924e533ca8d1601ec7478'
MIN_SECONDS = 481.0


def file_sha(path):
    h = sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    src = out/'src.git'
    url = subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], check=True,
                         capture_output=True, text=True).stdout.strip()
    subprocess.run(['git', 'clone', '--bare', '--filter=blob:none', '--no-tags', '--single-branch',
                    '--branch', BRANCH, url, str(src)], check=True, capture_output=True)
    subprocess.run(['git', '--git-dir', str(src), 'cat-file', '-e', f'{DATA_COMMIT}^{{commit}}'], check=True)

    def show(path, dest=None):
        r = subprocess.run(['git', '--git-dir', str(src), 'show', f'{DATA_COMMIT}:{path}'], capture_output=True)
        if r.returncode:
            raise SystemExit(f'git show {path}: {r.stderr.decode()[-500:]}')
        if dest is not None:
            Path(dest).write_bytes(r.stdout)
        return r.stdout

    def restore(folder, dl, out_wav):
        parts = json.loads(show(f'{folder}/parts.json', dl/'parts.json'))
        receipt = json.loads(show(f'{folder}/receipt.json', dl/'receipt.json'))
        pcm, frames = sha256(), 0
        with wave.open(str(out_wav), 'wb') as dst:
            dst.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
            for part in parts['parts']:
                path = dl/part['file']
                show(f'{folder}/{part["file"]}', path)
                if file_sha(path) != part['sha256'] or frames != part['first_sample_pair']:
                    raise SystemExit(f'digest or order mismatch at {folder}/{part["file"]}')
                with sf.SoundFile(str(path)) as f:
                    if (f.samplerate, f.channels, f.frames) != (48000, 2, part['sample_pairs']):
                        raise SystemExit(f'unexpected geometry in {path}')
                    for block in f.blocks(blocksize=480000, dtype='int16'):
                        raw = block.astype('<i2', copy=False).tobytes()
                        pcm.update(raw)
                        dst.writeframesraw(raw)
                        frames += len(block)
                path.unlink()
        if frames != receipt['sample_pairs'] or pcm.hexdigest() != receipt['iq_pcm_sha256']:
            raise SystemExit(f'{folder}: reassembled PCM differs from the recorder receipt')
        return dict(sample_pairs=frames, iq_pcm_sha256=pcm.hexdigest(), started_utc=receipt.get('started_utc'))

    readme = show('README.md').decode()
    rows = []
    for line in readme.splitlines():
        m = re.match(r'\|\s*`(session-M/[^`]*-6122-[^`]*)`\s*\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*([+-]?\d+)\s*\|'
                     r'\s*([^|]*)\|\s*([\d.]+)\s*\|', line)
        if m and float(m.group(6)) >= MIN_SECONDS:
            rows.append(dict(recording=m.group(1), receiver=m.group(2), tuned_hz=int(m.group(3)),
                             drm_offset_hz=int(m.group(4)), started=m.group(5).strip(), seconds=float(m.group(6))))
    rows.sort(key=lambda r: r['recording'].split('-')[-1])
    segments = []
    for i, r in enumerate(rows, 1):
        label = f'seg{i:02d}'
        if r['drm_offset_hz'] != 18000 or r['tuned_hz'] != 6122000:
            raise SystemExit(f'unexpected tuning in {r}')
        dl = out/'dl'/label
        dl.mkdir(parents=True)
        wav48, wav12 = out/f'{label}-48k.wav', out/f'{label}-12k.wav'
        info = restore(r['recording'], dl, wav48)
        ext = subprocess.run([sys.executable, '-I', '-B', str(ROOT/'scripts/extract_iq_channel.py'), str(wav48),
                              str(wav12), '--offset-hz', '18000'], cwd=ROOT, check=True, capture_output=True,
                             text=True)
        wav48.unlink()
        segments.append(dict(r, label=label, data_commit=DATA_COMMIT, **info, wav12_sha256=file_sha(wav12),
                             extract_stdout=ext.stdout[-2000:]))
        (out/'segments.json').write_text(json.dumps(segments, indent=1) + '\n')
        print(label, r['recording'], r['seconds'], flush=True)
    shutil.rmtree(src)
    (out/'restore_done.json').write_text(json.dumps(dict(data_commit=DATA_COMMIT, readme_rows=len(rows),
                                                         segments=len(segments)), indent=1) + '\n')


if __name__ == '__main__':
    main()
