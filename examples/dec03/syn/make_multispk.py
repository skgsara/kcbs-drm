#!/usr/bin/env python3
"""Concatenate a fixed multi-speaker selection from an utterance corpus into one WAV (held-out source).

    python examples/dec03/syn/make_multispk.py CORPUS_ROOT PER_SPEAKER_S TOTAL_S OUT.wav

Built for the Pansori TEDxKR corpus (OpenSLR 58): CORPUS_ROOT/<speaker>/<talk>/<utterance>.flac.
Selection is fixed in advance and does not look at the audio content:
  - speakers in sorted directory-name order;
  - within a speaker, every .flac under it in sorted path order;
  - utterances are taken whole until the speaker has PER_SPEAKER_S seconds or more;
  - speakers are added until the total reaches TOTAL_S seconds.
Utterances are joined with 0.25 s of silence, at the corpus sample rate (all files must share it).
OUT.json beside OUT.wav lists every file used, its duration and the speaker order.
"""
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf


def main():
    root, per, total, out = Path(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4])
    speakers = sorted(p for p in root.iterdir() if p.is_dir())
    pieces, used, rate, t = [], [], None, 0.0
    for spk in speakers:
        if t >= total:
            break
        got = 0.0
        for f in sorted(spk.rglob('*.flac')):
            if got >= per:
                break
            x, sr = sf.read(f, dtype='int16', always_2d=True)
            rate = rate or sr
            if sr != rate:
                raise SystemExit(f'sample rate {sr} != {rate}: {f}')
            x = x[:, 0]
            pieces += [x, np.zeros(int(0.25*sr), np.int16)]
            d = len(x)/sr
            got += d
            used.append(dict(speaker=spk.name, file=str(f.relative_to(root)), seconds=round(d, 3)))
        t += got
    pcm = np.concatenate(pieces)
    sf.write(out, pcm, rate, subtype='PCM_16')
    meta = dict(root=str(root), per_speaker_s=per, total_s=total, rate=rate, seconds=round(len(pcm)/rate, 3),
                speakers=list(dict.fromkeys(u['speaker'] for u in used)), files=used)
    out.with_suffix('.json').write_text(json.dumps(meta, indent=1, ensure_ascii=False) + '\n')
    print(f'{len(meta["speakers"])} speakers, {len(used)} utterances, {meta["seconds"]} s at {rate} Hz')


if __name__ == '__main__':
    main()
