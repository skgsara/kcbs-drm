#!/usr/bin/env python3
"""Restore the session-M recordings tuned to 6122 kHz from branch data-nov29-prospective-iq, and cut out
the 6140 kHz DRM channel (+18 kHz) at 12 kHz.

    python -I examples/dec03/carousel-v1/restore_sessM.py OUT

Run from the repository root after `git fetch --filter=blob:none origin data-nov29-prospective-iq`
(FETCH_HEAD, or REF in the environment). Reads the branch README's recording table, keeps rows
`session-M/*-6122-*` with at least 240 s, and for each, in start order (labels seg01, seg02, ...):
  - `git show REF:<recording>/{parts.json,receipt.json,part-NN.flac}` into OUT/dl/<label>/ (a new
    directory per recording; files read only by soundfile and json);
  - checks each part's SHA-256 and first sample pair against parts.json, and the reassembled PCM's
    SHA-256 and length against receipt.json (the branch's restore.py procedure);
  - writes OUT/<label>-48k.wav, then scripts/extract_iq_channel.py --offset-hz 18000 -> OUT/<label>-12k.wav,
    then deletes the 48 kHz WAV and the FLAC parts.
OUT/segments.json maps labels to recordings. Session E is not touched (B0 reserves it for v2's test).
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import wave

import soundfile as sf

ROOT = Path.cwd()
REF = os.environ.get('REF', 'FETCH_HEAD')
MIN_SECONDS = 240.0


def show(path, dest=None):
    out = subprocess.run(['git', 'show', f'{REF}:{path}'], cwd=ROOT, check=True, capture_output=True).stdout
    if dest is not None:
        Path(dest).write_bytes(out)
    return out


def restore(folder, dl, out_wav):
    parts = json.loads(show(f'{folder}/parts.json', dl/'parts.json'))
    receipt = json.loads(show(f'{folder}/receipt.json', dl/'receipt.json'))
    pcm, frames = sha256(), 0
    with wave.open(str(out_wav), 'wb') as dst:
        dst.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
        for part in parts['parts']:
            path = dl/part['file']
            show(f'{folder}/{part["file"]}', path)
            if sha256(path.read_bytes()).hexdigest() != part['sha256'] or frames != part['first_sample_pair']:
                raise SystemExit(f'digest or order mismatch at {folder}/{part["file"]}')
            with sf.SoundFile(str(path)) as src:
                if (src.samplerate, src.channels, src.frames) != (48000, 2, part['sample_pairs']):
                    raise SystemExit(f'unexpected geometry in {path}')
                for block in src.blocks(blocksize=480000, dtype='int16'):
                    raw = block.astype('<i2', copy=False).tobytes()
                    pcm.update(raw)
                    dst.writeframesraw(raw)
                    frames += len(block)
            path.unlink()
    if frames != receipt['sample_pairs'] or pcm.hexdigest() != receipt['iq_pcm_sha256']:
        raise SystemExit(f'{folder}: reassembled PCM differs from the recorder receipt')
    return dict(sample_pairs=frames, iq_pcm_sha256=pcm.hexdigest(), started_utc=receipt.get('started_utc'))


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    readme = show('README.md').decode()
    rows = []
    for line in readme.splitlines():
        m = re.match(r'\|\s*`(session-M/[^`]*-6122-[^`]*)`\s*\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*([+-]?\d+)\s*\|\s*([^|]*)\|\s*([\d.]+)\s*\|', line)
        if m and float(m.group(6)) >= MIN_SECONDS:
            rows.append(dict(recording=m.group(1), receiver=m.group(2), tuned_hz=int(m.group(3)),
                             drm_offset_hz=int(m.group(4)), started=m.group(5).strip(), seconds=float(m.group(6))))
    rows.sort(key=lambda r: r['recording'].split('-')[-1])
    segments = []
    for i, r in enumerate(rows, 1):
        label = f'seg{i:02d}'
        if r['drm_offset_hz'] != 18000:
            raise SystemExit(f'unexpected DRM offset in {r}')
        dl = out/'dl'/label
        dl.mkdir(parents=True)
        wav48 = out/f'{label}-48k.wav'
        info = restore(r['recording'], dl, wav48)
        ext = subprocess.run([sys.executable, '-I', str(ROOT/'scripts/extract_iq_channel.py'), str(wav48),
                              str(out/f'{label}-12k.wav'), '--offset-hz', '18000'],
                             cwd=ROOT, check=True, capture_output=True, text=True,
                             env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        wav48.unlink()
        segments.append(dict(r, label=label, **info, extract_stdout=ext.stdout[-2000:]))
        (out/'segments.json').write_text(json.dumps(segments, indent=1) + '\n')
        print(label, r['recording'], r['seconds'], flush=True)


if __name__ == '__main__':
    main()
