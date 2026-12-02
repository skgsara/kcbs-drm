"""Make independent complete Seoul IQ files and render them with frozen donor weights."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
from prepare_words import CORPUS, FOLDS, ROOT, digest, stock
sys.path.insert(0, str(ACOUSTICS / 'partial-speech-rf'))
from transmit import DIRECT_COLUMNS, MODULATOR, pack

MODEL_SHA = '872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30'
PROTOCOL_SHA = '58053346700ce364b73646061ef1d73e641c3ee36818c1ba5b73f4a45b10cb63'


def transmit(person, out):
    stream = CORPUS / 'prepared' / person / 'speech.192'
    provenance = json.loads((ACOUSTICS / 'vowel-korean/result.json').read_bytes())['provenance'][person]
    if digest(stream) != provenance['files']['speech.192']:
        raise ValueError('unexpected Seoul EVS source')
    direct = stock.base.direct_words(stream)
    if direct.shape != (12000, 33) or direct[:, ~DIRECT_COLUMNS].any():
        raise ValueError('expected four minutes of projected primary EVS')
    packets, _ = pack(direct[:, DIRECT_COLUMNS], np.random.SeedSequence([139819, int(person[1:])]))
    rows = out / 'rows.bin'
    iq = out / 'challenge.wav'
    rows.write_bytes(packets)
    with (out / 'modulation.log').open('w') as log:
        subprocess.run([MODULATOR, rows, iq], cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True)
    (out / 'sender.json').write_text(json.dumps(dict(iq_sha256=digest(iq), submitted_sha256=digest(rows),
            modulator_sha256=digest(MODULATOR), source_stream_sha256=digest(stream),
            original_frames=len(direct)), indent=2)+'\n')
    return iq


def render(person, out, model):
    directory = out / person
    directory.mkdir()
    iq = transmit(person, directory)
    # Subprocess receives only the IQ, frozen weights and fresh output path.
    with (directory / 'receive.log').open('w') as log:
        subprocess.run([sys.executable, '-B', ACOUSTICS / 'partial-speech-rf/receive.py',
                        iq, model, directory / 'rx'], stdout=log, stderr=subprocess.STDOUT, check=True)
    print(f'Completed {person}', flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('model', type=Path)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--speakers', nargs='+', choices=FOLDS[0]+FOLDS[1])
    a = p.parse_args()
    if digest(HERE / 'protocol.md') != PROTOCOL_SHA or digest(a.model) != MODEL_SHA:
        raise ValueError('unexpected research protocol or frozen model')
    a.output.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(lambda person:render(person, a.output.resolve(), a.model.resolve()),
                      a.speakers or FOLDS[0]+FOLDS[1]))
