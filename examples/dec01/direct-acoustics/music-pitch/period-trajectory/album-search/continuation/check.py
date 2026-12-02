"""Freeze two fresh single-IQ receptions, then apply the unchanged catalogue search."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import search


def freeze(out, inputs):
    out.mkdir(parents=True, exist_ok=False)
    records = {}
    for name, directory in zip(('3205', '6140'), inputs):
        report = json.loads((directory / 'report.json').read_bytes())
        track = directory / 'repeat-rate' / 'periods.npz'
        signed = directory / 'repeat-rate' / 'estimate-001.wav'
        if search.digest(track) != report['track_sha256'] or search.digest(signed) != report['files'][0]['sha256']:
            raise ValueError('receiver output changed')
        with np.load(track) as src:
            if not np.array_equal(src['native_word'], np.arange(2631294000, 2631294600)):
                raise ValueError('incomplete follow-up reception')
            hz, support = src['repeat_hz'], src['tcx_support']
        rate, wave = wavfile.read(signed)
        if rate != 32000 or len(wave) != 600 * 640:
            raise ValueError('incorrect sampling clock')
        dest = out / (name + '.npz')
        np.savez_compressed(dest, sequence=hz, support=support, waveform=wave)
        records[name] = dict(file=dest.name, sha256=search.digest(dest), raw_iq_sha256=report['iq_sha256'],
                             track_sha256=search.digest(track), wav_sha256=search.digest(signed),
                             tcx_frames=int(support.sum()))
    for key in ('sha256', 'track_sha256', 'wav_sha256'):
        if records['3205'][key] != records['6140'][key]:
            raise ValueError('independent IQ results differ')
    search.write_json(out / 'forecast.json', dict(forecasts=records, protocol_sha256=search.digest(HERE / 'protocol.md')))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('freeze', 'search'))
    p.add_argument('out', type=Path)
    p.add_argument('iq_receptions', nargs=2, type=Path)
    p.add_argument('--album', type=Path)
    args = p.parse_args()
    if args.action == 'freeze':
        freeze(args.out, args.iq_receptions)
    else:
        if args.album is None:
            p.error('search requires --album')
        wave = args.iq_receptions[0] / 'repeat-rate' / 'estimate-001.wav'
        search.run(args.album, args.out/'forecast.json', wave, args.out/'results.json', 139.2531875, HERE/'protocol.md')
