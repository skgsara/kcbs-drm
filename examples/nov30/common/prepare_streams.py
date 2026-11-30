"""Download, level and EVS-encode the audio used by the phase-1 experiments (A1, A2).

    python examples/nov30/common/prepare_streams.py OUT_DIR

Two disjoint pools, neither touching the sealed syn-test sources:
  eval   the syn-dev sources of scripts/build_mask_benchmark.py (pinned URLs and SHA-256)
  prior  the "public audio in no benchmark split" of scripts/mask_method_params.py (TRAIN_SOURCES)
Each source is encoded exactly like the benchmark (EVS_cod -q -max_band SWB 13200 32, -20 dBFS RMS,
-1 dBFS peak) and decoded once with the stock decoder at 32 kHz. Writes per source: <pool>/<name>.npz with
frames (N x 33 uint8), input_pcm and clean_pcm (int16, 32 kHz), plus receipt.json with hashes.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_mask_benchmark as bmb  # noqa: E402
import mask_method_params as mmp  # noqa: E402

SEALED = {s['name'] for s in bmb.SOURCES if s['split'] == 'syn-test'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(out):
    out = Path(out)
    receipt = []
    pools = [('eval', [s for s in bmb.SOURCES if s['split'] == 'syn-dev']),
             ('prior', [dict(s, kind='url') for s in mmp.TRAIN_SOURCES])]
    for pool, sources in pools:
        (out / pool).mkdir(parents=True, exist_ok=True)
        for src in sources:
            assert src['name'] not in SEALED, src['name']
            target = out / pool / (src['name'] + '.npz')
            if target.exists():
                continue
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                tmp = Path(tmp)
                if src['kind'] == 'g192':
                    pcm, record = bmb.source_audio(src, out, tmp)
                else:
                    download = out / 'downloads' / src['name']
                    existing = sorted(download.glob('*')) if download.exists() else []
                    path = existing[0] if existing else bmb.fetch(src, download)
                    if src.get('sha256') and sha(path) != src['sha256']:
                        raise RuntimeError(f"{src['name']}: hash mismatch")
                    record = dict(path=str(path.relative_to(out)), sha256=sha(path), url=src['url'])
                    pcm = bmb.pcm_32k(path, src.get('start'), src.get('seconds'))
                pcm, gain_db = bmb.normalise(pcm)
                frames, stream = bmb.encode(pcm, tmp, src['name'])
                raw = tmp / 'clean.raw'
                subprocess.run([str(bmb.EVS_DEC), '-q', '32', str(stream), str(raw)], check=True, capture_output=True)
                clean = np.fromfile(raw, '<i2')
                np.savez_compressed(target, frames=frames, input_pcm=pcm, clean_pcm=clean)
            row = dict(pool=pool, name=src['name'], content=src.get('content'), frames=int(len(frames)),
                       groups=int(len(frames) // 60), gain_db=round(float(gain_db), 2), input=record,
                       npz_sha256=sha(target))
            receipt.append(row)
            print(json.dumps(row), flush=True)
    old = json.loads((out / 'receipt.json').read_text()) if (out / 'receipt.json').exists() else []
    (out / 'receipt.json').write_text(json.dumps(old + receipt, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
