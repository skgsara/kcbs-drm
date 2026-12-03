#!/usr/bin/env python3
"""Stage the data branch `data-dec03-handoff`: session-1 capture recordings and the runtime files that the
frozen dec03 manifests pin, which live only under work/ (2026-12-03).

    python -I examples/dec03/capture/pack_handoff.py STAGE_DIR

STAGE_DIR must not exist. It receives, in the layout of `data-nov29-prospective-iq`:
  - session-1/<recording>/part-NN.flac   300 s parts of the recorder's 16-bit stereo 48 kHz I/Q;
    parts.json (per-part SHA-256 and sample ranges), receipt.json (the recorder's receipt),
    timing.csv.gz (packet timing). Every WAV in work/cap-dec03/raw is packed, after its PCM SHA-256 and
    sample count are checked against its receipt.
  - artifacts/<path under work/>: the pinned runtime files (ARTIFACTS below), MANIFEST.sha256 over them,
    and restore_artifacts.sh, which copies them back under work/ and verifies the hashes.
  - restore.py (copied from data-nov29-prospective-iq at 871ff9c5), README.md, .gitignore.
"""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT/'work/cap-dec03/raw'
PART_S = 300
RATE = 48000
DATA_BRANCH = 'data-nov29-prospective-iq'
DATA_COMMIT = '871ff9c5b50f9545cc5924e533ca8d1601ec7478'
ARTIFACTS = [
    'work/dec03-rerank/model-v3-signed-nostatic.pkl',
    'work/dec03-rerank/rerank-cv-v3.json',
    'work/devsets/devvals.npz',
    'work/devsets/dev1246.npz',
    'work/devsets/dev0448.npz',
    'work/evs_gcc_independent/EVS_dec',
    'work/evs_gcc_independent/EVS_cod',
    'work/dec03-lsf/EVS_dec_lsfsweep',
    'work/evs_traced/EVS_dec_traced',
    'work/evs_traced/decoder_traced.c',
    'work/evs_traced/traced.rsp',
]
TARS = {'work/methods/params/build': 'artifacts/work-methods-params-build.tar'}


def digest(path):
    h = sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def pack_recording(wav, dest):
    receipt = json.loads(Path(str(wav) + '.json').read_text())
    dest.mkdir(parents=True)
    parts, pcm, n = [], sha256(), 0
    with sf.SoundFile(str(wav)) as src:
        if (src.samplerate, src.channels) != (RATE, 2):
            raise SystemExit(f'{wav}: unexpected geometry')
        k = 0
        while True:
            block = src.read(PART_S*RATE, dtype='int16', always_2d=True)
            if not len(block):
                break
            k += 1
            pcm.update(block.astype('<i2', copy=False).tobytes())
            path = dest/f'part-{k:02d}.flac'
            sf.write(str(path), block, RATE, subtype='PCM_16', format='FLAC')
            parts.append(dict(file=path.name, first_sample_pair=n, sample_pairs=len(block),
                              bytes=path.stat().st_size, sha256=digest(path)))
            n += len(block)
    if n != receipt['sample_pairs'] or pcm.hexdigest() != receipt['iq_pcm_sha256']:
        raise SystemExit(f'{wav}: PCM differs from its receipt')
    (dest/'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    summary = {k: receipt.get(k) for k in ('origin', 'frequency_hz', 'started_utc', 'sample_pairs', 'sample_seconds',
                                           'iq_pcm_sha256', 'error', 'timestamp_jumps_over_one_sample')}
    (dest/'parts.json').write_text(json.dumps(dict(receipt_summary=summary, part_seconds=PART_S, parts=parts),
                                              indent=2) + '\n')
    timing = Path(str(wav) + '.timing.csv')
    if timing.exists():
        with open(timing, 'rb') as f, open(dest/'timing.csv.gz', 'wb') as raw, \
                gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as g:
            shutil.copyfileobj(f, g)
    return dict(recording=f'session-1/{dest.name}', started=receipt.get('started_utc'),
                seconds=receipt.get('sample_seconds'), parts=len(parts), pcm=receipt['iq_pcm_sha256'][:16])


def main():
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=False)
    rows = [pack_recording(w, stage/'session-1'/w.stem) for w in sorted(RAW.glob('*.wav'))]
    art = stage/'artifacts'
    lines = []
    for rel in ARTIFACTS:
        dst = art/rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/rel, dst)
        lines.append(f'{digest(dst)}  {rel}')
    for rel, tarname in TARS.items():
        with tarfile.open(stage/tarname, 'w') as t:
            t.add(ROOT/rel, arcname=rel)
        lines.append(f'{digest(stage/tarname)}  {tarname[len("artifacts/"):]}')
    (art/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')
    (art/'restore_artifacts.sh').write_text(RESTORE_SH)
    url = subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], check=True, capture_output=True,
                         text=True).stdout.strip()
    tmp = stage.parent/(stage.name + '-src.git')
    subprocess.run(['git', 'clone', '-q', '--bare', '--filter=blob:none', '--no-tags', '--single-branch', '--branch',
                    DATA_BRANCH, url, str(tmp)], check=True)
    restore = subprocess.run(['git', '--git-dir', str(tmp), 'show', f'{DATA_COMMIT}:restore.py'], check=True,
                             capture_output=True).stdout
    shutil.rmtree(tmp)
    (stage/'restore.py').write_bytes(restore)
    (stage/'.gitignore').write_text('*.wav\n')
    table = '\n'.join(f'| `{r["recording"]}` | {r["started"]} | {r["seconds"]} | {r["parts"]} | `{r["pcm"]}…` |'
                      for r in rows)
    (stage/'README.md').write_text(README.format(table=table, manifest=''.join(f'    {l}\n' for l in lines)))
    print(json.dumps(dict(stage=str(stage), recordings=len(rows), artifacts=len(lines))))


RESTORE_SH = r'''#!/bin/bash
# Copy the pinned runtime files back under work/ of a kcbs-drm checkout and verify their hashes.
#   bash artifacts/restore_artifacts.sh /path/to/kcbs-drm
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$1
while read -r hash rel; do
  case "$rel" in
    *.tar) tar -xf "$HERE/$rel" -C "$REPO" ;;
    *) mkdir -p "$REPO/$(dirname "$rel")"; cp -p "$HERE/$rel" "$REPO/$rel" ;;
  esac
  echo "$hash  $HERE/$rel" | sha256sum -c --quiet -
done < "$HERE/MANIFEST.sha256"
chmod +x "$REPO"/work/evs_gcc_independent/EVS_dec "$REPO"/work/evs_gcc_independent/EVS_cod \
         "$REPO"/work/dec03-lsf/EVS_dec_lsfsweep "$REPO"/work/evs_traced/EVS_dec_traced
echo "restored and verified $(wc -l < "$HERE/MANIFEST.sha256") entries into $REPO/work"
'''

README = '''# KCBS-2 capture session 1 and pinned dec03 runtime files (2026-12-03)

Made by `examples/dec03/capture/pack_handoff.py` on branch `claude/confident-feynman-iuicnp`, so that a new
container can continue the capture evaluation ([protocol](../../tree/main/examples/dec03/capture/protocol.md),
amendment 2 in `examples/dec03/capture/amend2/`) and carousel-v1 arm P.

## session-1/

The original `iq48` recordings of capture session 1 (2026-12-03, 12:55–14:03 UTC): JL1EDU (Yokohama, `jl1edu-`)
and 7L4IOU (Edogawa, `edo-`), each on 6140 kHz (KCBS DRM) and 6100 kHz (AM), one WAV per server connection.
Session 1's capture evaluation is final (no evaluation). Carousel-v1 arm P (sessions 1 and 2) still reads its
6140 kHz recordings.

Each folder holds `part-NN.flac` (300 s parts of the signed 16-bit stereo I/Q at 48 kHz), `parts.json`,
`receipt.json` (the recorder's receipt) and `timing.csv.gz` (packet timing). Rebuild and verify a WAV with

```sh
python restore.py session-1/<recording> <recording>.wav
gunzip -c session-1/<recording>/timing.csv.gz > <recording>.wav.timing.csv
cp session-1/<recording>/receipt.json <recording>.wav.json
```

The capture scripts expect `work/cap-dec03/raw/<recording>.wav` with `.wav.json` and `.wav.timing.csv` beside it.

| recording | started (UTC) | seconds | parts | PCM SHA-256 |
|---|---|---:|---:|---|
{table}

## artifacts/

Runtime files that live under `work/` (not in git) and whose hashes the frozen dec03 manifests pin
(`examples/dec03/live-v3/MANIFEST.sha256`, `examples/dec03/capture/MANIFEST.sha256`): the v3 re-ranker model,
the DEV densities (derived from the two DEV captures only), and the built EVS binaries. The EVS reference source
itself is not included; download it as `docs/handoff-2026-12-01.md` describes (TS 26.443, `26443-g30.zip`).

```sh
bash artifacts/restore_artifacts.sh /path/to/kcbs-drm
```

`artifacts/MANIFEST.sha256`:

{manifest}'''


if __name__ == '__main__':
    main()
