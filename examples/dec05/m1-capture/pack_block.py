#!/usr/bin/env python3
"""Stage the closed recording cells of a registered block as a data-branch tree (lossless FLAC, the layout of
`data-dec04-capture`), without touching the block directory.

    nice -n 19 python3 -I examples/dec05/m1-capture/pack_block.py BLOCK_DIR STAGE_DIR [--limit N] [--note TEXT ...]

BLOCK_DIR is work/m1-blocks/<block_id> (it holds start_end.txt and the per-cell WAV, receipt and timing files).
STAGE_DIR is created if absent and may be reused: a cell that is already staged (its parts.json exists) is skipped,
so the command can be run again as more cells close. Nothing is ever overwritten.

A cell is CLOSED when its receipt (`<cell>.wav.json`) is non-empty JSON that holds `wall_seconds` and `iq_pcm_sha256`
(the recorder creates the file empty at the start of a cell and fills it in at the end). Open cells are not read.
Each closed cell is packed with the frozen `pack_recording` of examples/dec03/capture/pack_handoff.py (imported,
unchanged): 300 s FLAC parts, parts.json, receipt.json, timing.csv.gz, after the reassembled PCM's SHA-256 and sample
count are checked against the recorder's receipt. A cell that fails that check is not staged; it is listed and the
exit status is 1.

Layout under STAGE_DIR:
  <block_id>/<cell>/part-NN.flac, parts.json, receipt.json, timing.csv.gz, MANIFEST.sha256   (per cell)
  block.json        start_end.txt, the registry line, every cell found in BLOCK_DIR with its state, per-channel
                    recorded intervals and the gaps between them (computed from the receipts)
  README.md, restore.py (the copy in data-dec04-capture), .gitignore
  MANIFEST.sha256   covers restore.py, .gitignore, block.json and every per-cell MANIFEST.sha256 (which covers the
                    cell's files); it does not cover README.md or itself
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/capture'))
from pack_handoff import RATE, digest, pack_recording  # noqa: E402  (frozen module, imported unchanged)

RESTORE_SRC = ROOT/'work/dec04-pack/restore.py'
REGISTRY = ROOT/'examples/dec05/m1-capture/results/session/recorded-blocks.txt'
MIN_FREE = 8 << 30


def parse_utc(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00')).astimezone(timezone.utc)


def read_cell(wav):
    """('closed', receipt) | ('open', None) | ('unverifiable', receipt)."""
    rj = Path(str(wav) + '.json')
    if not rj.exists() or rj.stat().st_size == 0:
        return 'open', None
    try:
        r = json.loads(rj.read_text())
    except ValueError:
        return 'open', None
    if 'wall_seconds' not in r:
        return 'open', None
    if 'iq_pcm_sha256' not in r or 'sample_pairs' not in r or 'started_utc' not in r:
        return 'unverifiable', r
    return 'closed', r


def channel_of(stem):
    return stem.rsplit('-', 1)[0]


def cell_manifest(cell):
    lines = sorted(f'{digest(p)}  {p.name}' for p in cell.iterdir() if p.is_file() and p.name != 'MANIFEST.sha256')
    (cell/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')


def coverage(cells):
    """Per channel: recorded intervals (receipt start + sample_pairs / 48 kHz) and the gaps between them."""
    out = {}
    for ch in sorted({c['channel'] for c in cells}):
        iv = sorted((parse_utc(c['started_utc']), c['stem'], c['sample_pairs']) for c in cells
                    if c['channel'] == ch and c['state'] == 'closed' and c['sample_pairs'])
        rows, gaps, prev_end = [], [], None
        for start, stem, pairs in iv:
            end = start + timedelta(seconds=pairs/RATE)
            if prev_end is not None and (start - prev_end).total_seconds() > 5:
                gaps.append(dict(from_utc=prev_end.isoformat(), to_utc=start.isoformat(),
                                 seconds=round((start - prev_end).total_seconds(), 1)))
            rows.append(dict(cell=stem, start_utc=start.isoformat(), end_utc=end.isoformat(),
                             seconds=round(pairs/RATE, 1)))
            prev_end = max(prev_end, end) if prev_end else end
        out[ch] = dict(recorded_seconds=round(sum(r['seconds'] for r in rows), 1), intervals=rows, gaps_over_5s=gaps)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('block_dir')
    ap.add_argument('stage_dir')
    ap.add_argument('--limit', type=int, default=0, help='pack at most N new cells this run (0 = all closed ones)')
    ap.add_argument('--note', action='append', default=[], help='free-text note kept in block.json and README.md')
    a = ap.parse_args()
    block, stage = Path(a.block_dir).resolve(), Path(a.stage_dir).resolve()
    if ROOT in stage.parents or stage == ROOT:
        if not str(stage).startswith(str(ROOT/'work') + os.sep):
            raise SystemExit('STAGE_DIR inside the code repository must be under work/')
    block_id = block.name
    start_end = dict(l.split('=', 1) for l in (block/'start_end.txt').read_text().split())
    registry = [l for l in REGISTRY.read_text().splitlines() if l.startswith(block_id + ',')]
    if len(registry) != 1 or registry[0] != f'{block_id},{start_end["start_utc"]},{start_end["end_utc"]}':
        raise SystemExit(f'{block_id}: registry line missing or different from start_end.txt: {registry}')
    wavs = sorted(block.glob('*.wav'), key=lambda p: (p.stem.rsplit('-', 1)[1], p.stem))
    if not wavs:
        raise SystemExit(f'{block}: no WAV files')
    stage.mkdir(parents=True, exist_ok=True)
    bdir = stage/block_id
    bdir.mkdir(exist_ok=True)
    cells, failed, packed_now = [], [], 0
    for wav in wavs:
        state, r = read_cell(wav)
        c = dict(stem=wav.stem, channel=channel_of(wav.stem), state=state, wav_bytes=wav.stat().st_size)
        if r:
            c.update(started_utc=r.get('started_utc'), sample_pairs=r.get('sample_pairs'),
                     sample_seconds=r.get('sample_seconds'), error=r.get('error'),
                     target_reached=r.get('sample_target_reached'), iq_pcm_sha256=r.get('iq_pcm_sha256'))
        c['staged'] = (bdir/wav.stem/'parts.json').exists()
        if state == 'closed' and not c['staged'] and (not a.limit or packed_now < a.limit):
            free = shutil.disk_usage(stage).free
            if free < MIN_FREE:
                raise SystemExit(f'only {free >> 30} GiB free under {stage}: stop before packing {wav.stem}')
            tmp = bdir/f'.tmp-{wav.stem}'
            if tmp.exists():
                shutil.rmtree(tmp)
            try:
                pack_recording(wav, tmp)
            except SystemExit as e:
                shutil.rmtree(tmp, ignore_errors=True)
                c['pack_error'] = str(e)
                failed.append(c)
            else:
                cell_manifest(tmp)
                os.rename(tmp, bdir/wav.stem)
                c['staged'] = True
                packed_now += 1
        cells.append(c)
    for c in cells:
        if c['state'] == 'closed' and c['sample_pairs'] is not None and not c.get('staged') and 'pack_error' not in c:
            c['note'] = 'closed but not packed yet (--limit)'
    cov = coverage(cells)
    notes = list(a.note)
    block_json = dict(block_id=block_id, start_end=start_end, registry_line=registry[0], notes=notes,
                      cells=cells, coverage=cov)
    (stage/'block.json').write_text(json.dumps(block_json, indent=2) + '\n')
    shutil.copy2(RESTORE_SRC, stage/'restore.py')
    (stage/'.gitignore').write_text('*.wav\n')
    rows = []
    for c in cells:
        if c.get('staged'):
            parts = json.loads((bdir/c['stem']/'parts.json').read_text())['parts']
            rows.append(f'| `{c["stem"]}` | {c["started_utc"]} | {c["sample_seconds"]} | {len(parts)} | '
                        f'`{c["iq_pcm_sha256"][:16]}…` | {c["error"] or ""} |')
    gaps = '\n'.join(f'- `{ch}`: {g["from_utc"]} to {g["to_utc"]} ({g["seconds"]} s)'
                     for ch, v in cov.items() for g in v['gaps_over_5s']) or '- none over 5 s'
    (stage/'README.md').write_text(README.format(
        block_id=block_id, start=start_end['start_utc'], end=start_end['end_utc'], rows='\n'.join(rows),
        gaps=gaps, notes='\n'.join(f'- {n}' for n in notes) or '- none'))
    lines = [f'{digest(stage/f)}  {f}' for f in ('.gitignore', 'block.json', 'restore.py')]
    lines += [f'{digest(m)}  {m.relative_to(stage)}' for m in sorted(bdir.glob('*/MANIFEST.sha256'))]
    (stage/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')
    n_closed = sum(c['state'] == 'closed' for c in cells)
    print(json.dumps(dict(stage=str(stage), block=block_id, cells_found=len(cells), closed=n_closed,
                          staged=sum(bool(c.get('staged')) for c in cells), packed_now=packed_now,
                          open=[c['stem'] for c in cells if c['state'] == 'open'],
                          unverifiable=[c['stem'] for c in cells if c['state'] == 'unverifiable'],
                          failed=[c['stem'] for c in failed])))
    sys.exit(1 if failed or any(c['state'] == 'unverifiable' for c in cells) else 0)


README = '''# KCBS-2 registered block {block_id}: four-channel I/Q recording (lossless)

Planned {start} to {end}. JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`), each on 6140 and 3205 kHz,
`iq48` (signed 16-bit stereo, I on channel one and Q on channel two, 48 kHz), one file per recording cell (a cell is
at most 1,200 s on the block's clock grid; a reconnect starts a new file). Made by
`examples/dec05/m1-capture/pack_block.py`; `restore.py` is the copy in `data-dec04-capture`.

The block is a registered capture: the programme selection and the analysis are fixed by
`docs/M1-capture-plan-2026-12-05.md` and the specs next to `examples/dec05/m1-capture/`, and no window is trimmed
after the fact. `block.json` lists every cell found in the recording directory with its state, each channel's recorded
intervals and the gaps between them.

Each cell folder holds `part-NN.flac` (300 s parts), `parts.json` (per-part SHA-256 and sample ranges), `receipt.json`
(the recorder's receipt), `timing.csv.gz` (packet timing) and `MANIFEST.sha256`. Rebuild and verify one WAV with

```sh
python restore.py {block_id}/<cell> <cell>.wav
gunzip -c {block_id}/<cell>/timing.csv.gz > <cell>.wav.timing.csv
cp {block_id}/<cell>/receipt.json <cell>.wav.json
```

`restore.py` refuses to write unless every part's digest and order, the reassembled PCM SHA-256 and the sample count
match the receipt. `MANIFEST.sha256` covers `restore.py`, `.gitignore`, `block.json` and every cell's
`MANIFEST.sha256`.

## Gaps between cells (more than 5 s, from the receipts)

{gaps}

## Notes

{notes}

## Cells

| cell | started (UTC) | seconds | parts | PCM SHA-256 | recorder error |
|---|---|---:|---:|---|---|
{rows}
'''


if __name__ == '__main__':
    main()
