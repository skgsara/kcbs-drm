"""Clear training streams for the params field model, without re-downloading.

    python examples/nov30/identifiability/params_bridge/prepare_train.py [--jobs 2] [--no-encode]

params' `--make-train` downloads mp.TRAIN_SOURCES and encodes each with build_mask_benchmark's
pcm_32k(start, seconds) -> normalise -> encode (EVS_cod -q -max_band SWB 13200 32).  The phase-1 prior pool
(work/phase1/streams/prior, examples/nov30/common/prepare_streams.py) encoded the same sources the same way.
This script checks, per source, that
  * the downloaded audio in work/phase1/streams/downloads/<name>/ has the SHA-256 the freeze recorded,
  * re-running make_train_streams' exact encode path on it gives frames byte-identical to the prior pool
    (SHA-256 of the frames array),
and writes work/a2/params/train/<name>.npz (frames only, like make_train_streams) plus receipt.json.
--no-encode skips the re-encode and only copies the prior-pool frames (hash check against the freeze audio only).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import tempfile
from pathlib import Path

import numpy as np

from common import OUT, PRIOR_STREAMS, ROOT, TRAIN_DIR, array_sha256, freeze, mp, sha256


def one(src, frozen, encode=True):
    import build_mask_benchmark as bmb
    name = src['name']
    dl = sorted((ROOT/'work/phase1/streams/downloads'/name).glob('*'))
    if len(dl) != 1:
        raise RuntimeError(f'{name}: expected one download, found {len(dl)}')
    audio_sha = sha256(dl[0])
    if audio_sha != frozen['sha256']:
        raise RuntimeError(f'{name}: audio {audio_sha} != frozen {frozen["sha256"]}')
    prior = np.load(PRIOR_STREAMS/(name + '.npz'))['frames']
    row = dict(src, sha256=audio_sha, frames=int(len(prior)), prior_frames_sha256=array_sha256(prior),
               frozen_frames=frozen['frames'], frames_match_frozen_count=int(len(prior)) == frozen['frames'])
    if encode:
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            pcm, gain_db = bmb.normalise(bmb.pcm_32k(dl[0], src['start'], src['seconds']))
            frames, stream = bmb.encode(pcm, Path(tmp), name)
        row.update(reencoded_frames_sha256=array_sha256(frames), gain_db=round(float(gain_db), 2),
                   reencode_identical=bool(frames.shape == prior.shape and np.array_equal(frames, prior)))
        if not row['reencode_identical']:
            raise RuntimeError(f'{name}: re-encoded frames differ from the prior pool')
    np.savez_compressed(TRAIN_DIR/(name + '.npz'), frames=prior)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--no-encode', action='store_true')
    a = ap.parse_args()
    TRAIN_DIR.mkdir(parents=True, exist_ok=True)
    frozen = {t['name']: t for t in freeze()['training_streams']}
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(lambda s: one(s, frozen[s['name']], not a.no_encode), mp.TRAIN_SOURCES))
    for r in rows:
        print(json.dumps({k: r[k] for k in r if k != 'url'}), flush=True)
    (TRAIN_DIR/'receipt.json').write_text(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
