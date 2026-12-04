#!/usr/bin/env python3
"""Stage the data branch `data-dec04-capture`: the screen-passing segment pairs of capture sessions 2 and 4
and their evaluation records (2026-12-04, after the capture evaluation ended with no evaluation).

    nice -n 19 python3 -I examples/dec04/capture-data/pack_dec04.py STAGE_DIR

STAGE_DIR must not exist. The layout follows `data-dec03-handoff`:
  - session-N/<recording>/part-NN.flac   300 s parts of the recorder's 16-bit stereo 48 kHz I/Q, with
    parts.json, receipt.json and timing.csv.gz. Each WAV's PCM SHA-256 and sample count are checked against
    its receipt by the frozen `pack_recording` of examples/dec03/capture/pack_handoff.py (imported, unchanged).
  - eval/<eval dir>/: the small records of the registered runs for these segments (ref_check.json,
    selection.json, centre.txt, choose.log, partner and AM-screen JSON, keyed report and rx JSON, run logs).
    The large derived audio (am-*.wav, keyed.wav, keyed.192) is not packed; it can be rebuilt from the I/Q.
  - restore.py (the copy in data-dec03-handoff, from data-nov29-prospective-iq at 871ff9c5), README.md,
    .gitignore.
Only the recordings listed in PAIRS are read.
"""
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/capture'))
from pack_handoff import digest, pack_recording  # noqa: E402

CAP = ROOT/'work/cap-dec03'
RESTORE_SRC = ROOT/'work/data-dec03-handoff/restore.py'

# (session, eval dir, 6140 stamp, 6140 recording, 6100 partner recording), partners from partner-*.txt
PAIRS = [
    (2, 'eval-s2', '20261203T220232Z', 'raw-s2/jl1edu-6140-20261203T220232Z', 'raw-s2/jl1edu-6100-20261203T220232Z'),
    (2, 'eval-s2-edo', '20261203T220040Z', 'raw-s2/edo-6140-20261203T220040Z', 'raw-s2/edo-6100-20261203T220042Z'),
    (2, 'eval-s2-edo', '20261203T222046Z', 'raw-s2/edo-6140-20261203T222046Z', 'raw-s2/edo-6100-20261203T222047Z'),
    (4, 'eval-s4', '20261204T102501Z', 'raw-s4/jl1edu-6140-20261204T102501Z', 'raw-s4/jl1edu-6100-20261204T102501Z'),
    (4, 'eval-s4-edo', '20261204T102501Z', 'raw-s4/edo-6140-20261204T102501Z', 'raw-s4/edo-6100-20261204T102501Z'),
]
EVAL_COMMON = ['ref_check.json', 'ref_check.log', 'selection.json', 'centre.txt', 'choose.log']


def copy_if(src, dst):
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return [str(dst)]
    return []


def main():
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=False)
    rows, evals = [], []
    for session, evdir, stamp, rec6140, rec6100 in PAIRS:
        partner = (CAP/evdir/f'partner-{stamp}.txt').read_text().strip()
        if partner != f'work/cap-dec03/{rec6100}.wav':
            raise SystemExit(f'{evdir} {stamp}: partner file says {partner}')
        for rec in (rec6140, rec6100):
            name = Path(rec).name
            r = pack_recording(CAP/f'{rec}.wav', stage/f'session-{session}'/name)
            r['recording'] = f'session-{session}/{name}'
            rows.append(r)
        ev = stage/'eval'/evdir
        for f in EVAL_COMMON:
            evals += copy_if(CAP/evdir/f, ev/f)
        evals += copy_if(CAP/evdir/f'partner-{stamp}.txt', ev/f'partner-{stamp}.txt')
        evals += copy_if(CAP/evdir/f'am-{stamp}.json', ev/f'am-{stamp}.json')
        evals += copy_if(CAP/evdir/f'keyed-{stamp}.log', ev/f'keyed-{stamp}.log')
        kd = CAP/evdir/f'keyed-{stamp}'
        for p in [kd/'report.json', *sorted((kd/'rx').glob('*.json')), *sorted((kd/'rx').glob('*.log'))]:
            evals += copy_if(p, ev/p.relative_to(CAP/evdir))
        evals += copy_if(CAP/f'{evdir}.log', stage/'eval'/f'{evdir}.log')
    shutil.copy2(RESTORE_SRC, stage/'restore.py')
    (stage/'.gitignore').write_text('*.wav\n')
    table = '\n'.join(f'| `{r["recording"]}` | {r["started"]} | {r["seconds"]} | {r["parts"]} | `{r["pcm"]}…` |'
                      for r in rows)
    (stage/'README.md').write_text(README.format(table=table))
    lines = sorted(f'{digest(p)}  {p.relative_to(stage)}' for p in stage.rglob('*')
                   if p.is_file() and p.name != 'MANIFEST.sha256')
    (stage/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')
    print(json.dumps(dict(stage=str(stage), recordings=len(rows), eval_files=len(set(evals)),
                          restore_sha256=digest(stage/'restore.py'))))


README = '''# KCBS-2 capture sessions 2 and 4: the screen-passing segment pairs (2026-12-04)

Made by `examples/dec04/capture-data/pack_dec04.py` on branch `claude/keen-tesla-rkap43`, after the registered
capture evaluation of hidden-role listener v3 ended with no evaluation
([results](../../tree/main/examples/dec03/capture/results.md), [addenda](../../tree/main/examples/dec03/capture/addenda.md)).
The recordings are development data now.

## What is here

The five 6140 kHz segments of sessions 2 and 4 that passed amendment 2's carrier screen, each with its 6100 kHz
partner, recorded from JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`):

- **session 2** (2026-12-03, KST morning): JL1EDU 220232Z (screen passed; 3 eligible windows, exit 4);
  Edogawa 220040Z (screen passed; 3 eligible windows) and 222046Z (chosen; failed reference check, coarse peak
  0.093).
- **session 4** (2026-12-04, KST evening, recorded on amendment 3's clock grid): 102501Z on both receivers
  (chosen on each; failed reference check, coarse peaks 0.058 JL1EDU and 0.098 Edogawa).

These are the passages in which KCBS's own 6100 kHz carrier was isolated, yet its AM programme did not align with
the keyed DRM audio. The rest of sessions 2–4 (about 27 GB) was not packed.

Each folder holds `part-NN.flac` (300 s parts of the signed 16-bit stereo I/Q at 48 kHz), `parts.json`,
`receipt.json` (the recorder's receipt) and `timing.csv.gz` (packet timing). Rebuild and verify a WAV with

```sh
python restore.py session-4/<recording> <recording>.wav
gunzip -c session-4/<recording>/timing.csv.gz > <recording>.wav.timing.csv
cp session-4/<recording>/receipt.json <recording>.wav.json
```

The capture scripts expect `work/cap-dec03/raw-s2/` or `raw-s4/<recording>.wav` with `.wav.json` and
`.wav.timing.csv` beside it.

`eval/` holds the registered runs' small records for these segments: `ref_check.json`, `selection.json`,
`centre.txt`, `choose.log`, the partner and AM-screen JSON, the keyed listener's report and receiver JSON, and the
run logs. The large derived audio (`am-*.wav`, `keyed.wav`) is not packed.

`MANIFEST.sha256` covers every file except itself.

| recording | started (UTC) | seconds | parts | PCM SHA-256 |
|---|---|---:|---:|---|
{table}
'''


if __name__ == '__main__':
    main()
