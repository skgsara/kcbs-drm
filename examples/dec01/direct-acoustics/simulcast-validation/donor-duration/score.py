"""Score the three frozen programme estimates on the two established AM comparisons."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'extended'))
from check_pcm import waveform_quality


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def run(frozen_dir, am_path):
    manifest = frozen_dir / 'frozen.json'
    frozen = json.loads(manifest.read_bytes())
    if (frozen['protocol_sha256'] != digest(HERE / 'protocol.md') or frozen['fold_zero_weights_sha256'] !=
            '7d24c0f31d472ef10fad8c52e81b39995f85aa5295bb64ccfe4c13e3221419aa'):
        raise ValueError('unexpected donor fit or protocol')
    samples = {}
    for arm, item in frozen['arms'].items():
        path = frozen_dir / item['file']
        if digest(path) != item['sha256'] or sf.info(path).subtype != 'PCM_16':
            raise ValueError('waveform differs from freeze')
        wave, rate = sf.read(path, dtype='int16')
        if wave.shape != (frozen['samples'],) or rate != 32000:
            raise ValueError('unexpected waveform grid')
        samples[arm] = wave
    if digest(am_path) != 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a':
        raise ValueError('unexpected AM')
    am, rate = sf.read(am_path)
    if rate != 12000:
        raise ValueError('unexpected AM rate')
    rows = {}
    for start in (57, 95):
        origin = frozen['first_slot']
        scores = {}
        for name, wave in samples.items():
            clip = wave[start * 32000:(start + 19) * 32000]
            scores[name] = waveform_quality(clip, am, origin + start * 50, origin, -326)
        rows[str(start)] = dict(arms=scores, differences={k:scores['candidate']['fixed'] - scores[k]['fixed'] for k in ('deployed', 'matched')})
    return dict(freeze_sha256=digest(manifest), scorer_sha256=digest(Path(__file__)), am_sha256=digest(am_path),
                rows=rows, consistent_improvement=all(min(r['differences'].values()) > 0 for r in rows.values()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['freeze', 'am', 'output']:
        p.add_argument(name, type=Path)
    a = p.parse_args()
    results = run(a.freeze, a.am)
    with a.output.open('x') as f:
        f.write(json.dumps(results, indent=2, allow_nan=False) + '\n')
