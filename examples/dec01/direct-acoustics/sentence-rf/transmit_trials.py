"""Author a fixed-duration, unlabeled EF0201 challenge with shuffled trial order."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from data import HERE, N, cohort, digest, read

sys.path.insert(0, str(HERE.parent / 'partial-speech-rf'))
from transmit import DIRECT_COLUMNS, MODULATOR, pack


def build(fold, variant, output):
    output.mkdir(parents=True, exist_ok=False)
    rows = [r for r in cohort() if r['fold'] == fold]
    rng = np.random.default_rng([72815, fold, variant])
    rows = [rows[i] for i in rng.permutation(len(rows))]
    visible = np.concatenate([read(r)[:,DIRECT_COLUMNS] for r in rows])
    if visible.shape != (128*N,22):
        raise ValueError('incomplete fixed-duration stimulus')
    packet_bytes, _ = pack(visible, np.random.SeedSequence([391204, fold, variant]))
    submitted = output / 'rows.bin'
    submitted.write_bytes(packet_bytes)
    iq = output / 'challenge.wav'
    with (output / 'modulate.log').open('w') as log:
        subprocess.run([MODULATOR, submitted, iq], cwd=output, check=True, stdout=log, stderr=subprocess.STDOUT)
    record = dict(fold=fold, variant=variant, ids=[r['id'] for r in rows], iq_sha256=digest(iq),
                  packets_sha256=digest(submitted), modulator_sha256=digest(MODULATOR))
    (output/'sender.json').write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('fold',type=int,choices=range(3))
    p.add_argument('variant',type=int,choices=range(2))
    p.add_argument('output',type=Path)
    a=p.parse_args()
    build(a.fold,a.variant,a.output.resolve())
