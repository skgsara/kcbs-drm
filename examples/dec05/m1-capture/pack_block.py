#!/usr/bin/env python3
"""Stage the closed recording cells of a registered block as a data-branch tree (lossless FLAC, the layout of
`data-dec04-capture`), without touching the block directory.

    nice -n 19 python3 -I examples/dec05/m1-capture/pack_block.py BLOCK_DIR STAGE_DIR [--limit N] [--final]
        [--note TEXT ...]

BLOCK_DIR is work/m1-blocks/<block_id> (it holds start_end.txt and the per-cell WAV, receipt and timing files).
STAGE_DIR is created if absent and may be reused: a cell folder that is already staged (its parts.json exists) is
skipped and never overwritten, so the command can be run again as more cells close. STAGE_DIR must not be, contain or
lie inside BLOCK_DIR. README.md, block.json, restore.py, .gitignore and MANIFEST.sha256 are rewritten on every run.

A cell is CLOSED when its receipt (`<cell>.wav.json`) is non-empty JSON that holds `wall_seconds` and `iq_pcm_sha256`
(the recorder creates the file empty at the start of a cell and fills it in at the end). Open cells are not read. A
cell the recorder never got to close (killed by SIGTERM or SIGKILL) stays open for ever and looks like a live one:
once every recorder has stopped, run with --final, which exits 1 and lists any cell that is still open.
Each closed cell is packed with the frozen `pack_recording` of examples/dec03/capture/pack_handoff.py (imported,
unchanged): 300 s FLAC parts, parts.json, receipt.json, timing.csv.gz, after the reassembled PCM's SHA-256 and sample
count are checked against the recorder's receipt. A cell that fails (PCM differs from its receipt, unreadable WAV,
any other error) is not staged, leaves no partial folder, is listed, and makes the exit status 1. A closed cell whose
timing CSV is missing is staged, flagged `timing_missing` in block.json, and also makes the exit status 1.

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
GAP_S = 5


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
    if not isinstance(r, dict) or 'wall_seconds' not in r:
        return 'open', None
    if 'iq_pcm_sha256' not in r or 'sample_pairs' not in r or 'started_utc' not in r:
        return 'unverifiable', r
    return 'closed', r


def sanitize(text, block, stage):
    """Error text goes into block.json and the README (a public branch): no local absolute paths."""
    for path, name in ((str(block), '<block>'), (str(stage), '<stage>'), (str(ROOT), '<repo>')):
        text = text.replace(path, name)
    return text


def channel_of(stem):
    return stem.rsplit('-', 1)[0]


def first_sample_time(r):
    """UTC time of the cell's first sample: the first packet timestamp minus its sample offset; the connect time
    (`started_utc`, taken before the grant and the websocket connect, 1-3 s early) when there is no timestamp."""
    ts = r.get('first_timestamp_sample_and_unix_ns')
    if ts and ts[0] is not None and ts[1]:
        return datetime.fromtimestamp(ts[1]/1e9 - ts[0]/RATE, timezone.utc), 'packet timestamp'
    return parse_utc(r['started_utc']), 'connect time'


def cell_manifest(cell):
    lines = sorted((f'{digest(p)}  {p.name}' for p in cell.iterdir() if p.is_file() and p.name != 'MANIFEST.sha256'),
                   key=lambda l: l.split('  ', 1)[1])
    (cell/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')


def union_seconds(spans):
    total, end = 0.0, None
    for s, e in sorted(spans):
        if end is None or s > end:
            total += (e - s).total_seconds()
            end = e
        elif e > end:
            total += (e - end).total_seconds()
            end = e
    return total


def gaps_of(spans):
    out, prev_end = [], None
    for start, end in sorted(spans):
        if prev_end is not None and (start - prev_end).total_seconds() > GAP_S:
            out.append(dict(from_utc=prev_end.isoformat(), to_utc=start.isoformat(),
                            seconds=round((start - prev_end).total_seconds(), 1)))
        prev_end = max(prev_end, end) if prev_end else end
    return out


def coverage(cells):
    """Per channel: the recorded interval of every closed cell (first sample time + sample_pairs / 48 kHz), whether it
    is on the branch, the union of the recorded seconds, and the gaps over GAP_S seconds between the cells that were
    recorded and between the cells that are on the branch."""
    out = {}
    for ch in sorted({c['channel'] for c in cells}):
        iv = sorted((c['t0'], c['stem'], c['sample_pairs'], bool(c.get('staged'))) for c in cells
                    if c['channel'] == ch and c['state'] == 'closed' and c['sample_pairs'])
        rows, spans, spans_on = [], [], []
        for start, stem, pairs, on in iv:
            end = start + timedelta(seconds=pairs/RATE)
            rows.append(dict(cell=stem, start_utc=start.isoformat(), end_utc=end.isoformat(),
                             seconds=round(pairs/RATE, 1), on_branch=on))
            spans.append((start, end))
            if on:
                spans_on.append((start, end))
        out[ch] = dict(recorded_seconds=round(union_seconds(spans), 1), on_branch_seconds=round(union_seconds(spans_on), 1),
                       intervals=rows, gaps_over_5s=gaps_of(spans), branch_gaps_over_5s=gaps_of(spans_on))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('block_dir')
    ap.add_argument('stage_dir')
    ap.add_argument('--limit', type=int, default=0, help='pack at most N new cells this run (0 = all closed ones)')
    ap.add_argument('--final', action='store_true', help='exit 1 if any cell is still open (use after the recorders stopped)')
    ap.add_argument('--note', action='append', default=[], help='free-text note kept in block.json and README.md')
    a = ap.parse_args()
    if a.limit < 0:
        raise SystemExit('--limit must be 0 or more')
    block, stage = Path(a.block_dir).resolve(), Path(a.stage_dir).resolve()
    if stage == block or block in stage.parents or stage in block.parents:
        raise SystemExit('STAGE_DIR must not be, contain or lie inside BLOCK_DIR')
    if (ROOT in stage.parents or stage == ROOT) and not str(stage).startswith(str(ROOT/'work') + os.sep):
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
    for left in bdir.glob('.tmp-*'):          # a run that was killed while packing
        if left.is_dir() and not left.is_symlink():
            shutil.rmtree(left)
        else:
            left.unlink()
    cells, failed, packed_now, guard_abort = [], [], 0, None
    for wav in wavs:
        state, r = read_cell(wav)
        c = dict(stem=wav.stem, channel=channel_of(wav.stem), state=state, wav_bytes=wav.stat().st_size)
        if r:
            c.update(started_utc=r.get('started_utc'), sample_pairs=r.get('sample_pairs'),
                     sample_seconds=r.get('sample_seconds'), error=r.get('error'),
                     target_reached=r.get('sample_target_reached'), iq_pcm_sha256=r.get('iq_pcm_sha256'))
            if state == 'closed':
                try:
                    c['t0'], c['t0_source'] = first_sample_time(r)
                    int(c['sample_pairs'])
                except (ValueError, TypeError, KeyError, OSError, OverflowError) as e:
                    c['state'], state = 'unverifiable', 'unverifiable'
                    c['pack_error'] = sanitize(f'receipt not usable: {type(e).__name__}: {e}', block, stage)
        c['staged'] = (bdir/wav.stem/'parts.json').exists()
        if state == 'closed' and not c['staged'] and (not a.limit or packed_now < a.limit) and not guard_abort:
            free = shutil.disk_usage(stage).free
            if free < MIN_FREE:
                guard_abort = f'only {free >> 30} GiB free under {stage}: stopped before packing {wav.stem}'
                print(guard_abort, file=sys.stderr)
            else:
                tmp = bdir/f'.tmp-{wav.stem}'
                try:
                    pack_recording(wav, tmp)
                    cell_manifest(tmp)
                    os.rename(tmp, bdir/wav.stem)
                except (Exception, SystemExit) as e:      # SystemExit: the PCM check of pack_recording
                    shutil.rmtree(tmp, ignore_errors=True)
                    c['pack_error'] = sanitize(f'{type(e).__name__}: {e}', block, stage)
                    failed.append(c)
                else:
                    c['staged'] = True
                    packed_now += 1
        if c['staged'] and state == 'closed':
            c['timing_missing'] = not (bdir/wav.stem/'timing.csv.gz').exists()   # pack_recording skips an absent CSV
        cells.append(c)
    for c in cells:
        if c['state'] == 'closed' and not c.get('staged') and 'pack_error' not in c:
            c['note'] = 'closed but not packed yet (--limit or a disk guard stop)'
    cov = coverage(cells)
    notes = list(a.note)
    block_json = dict(block_id=block_id, start_end=start_end, registry_line=registry[0], notes=notes, cells=[
        {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in c.items()} for c in cells], coverage=cov)
    (stage/'block.json').write_text(json.dumps(block_json, indent=2) + '\n')
    shutil.copy2(RESTORE_SRC, stage/'restore.py')
    (stage/'.gitignore').write_text('*.wav\n')
    rows = []
    for c in cells:
        if c.get('staged'):
            parts = json.loads((bdir/c['stem']/'parts.json').read_text())['parts']
            flag = ' (timing CSV missing)' if c.get('timing_missing') else ''
            rows.append(f'| `{c["stem"]}` | {c["started_utc"]} | {c["sample_seconds"]} | {len(parts)} | '
                        f'`{c["iq_pcm_sha256"][:16]}…` | {(c["error"] or "") + flag} |')
    gaps = '\n'.join(f'- `{ch}`: {g["from_utc"]} to {g["to_utc"]} ({g["seconds"]} s)'
                     for ch, v in cov.items() for g in v['branch_gaps_over_5s']) or '- none over 5 s'
    problems = [f'- `{c["stem"]}`: {c["pack_error"]}' for c in failed] + \
               [f'- `{c["stem"]}`: {c["note"]}' for c in cells if c.get('note')] + \
               [f'- `{c["stem"]}`: receipt present but unverifiable' for c in cells if c['state'] == 'unverifiable'] + \
               [f'- `{c["stem"]}`: not closed (empty or unfinished receipt), not on this branch' for c in cells
                if c['state'] == 'open']
    (stage/'README.md').write_text(README.format(
        block_id=block_id, start=start_end['start_utc'], end=start_end['end_utc'], rows='\n'.join(rows),
        gaps=gaps, notes='\n'.join(f'- {n}' for n in notes) or '- none',
        problems='\n'.join(problems) or '- none'))
    lines = [f'{digest(stage/f)}  {f}' for f in ('.gitignore', 'block.json', 'restore.py')]
    lines += [f'{digest(m)}  {m.relative_to(stage)}' for m in sorted(bdir.glob('*/MANIFEST.sha256'))]
    (stage/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')
    open_cells = [c['stem'] for c in cells if c['state'] == 'open']
    print(json.dumps(dict(stage=str(stage), block=block_id, cells_found=len(cells),
                          closed=sum(c['state'] == 'closed' for c in cells),
                          staged=sum(bool(c.get('staged')) for c in cells), packed_now=packed_now,
                          open=open_cells, unverifiable=[c['stem'] for c in cells if c['state'] == 'unverifiable'],
                          failed=[c['stem'] for c in failed],
                          timing_missing=[c['stem'] for c in cells if c.get('timing_missing')],
                          guard_abort=guard_abort)))
    unstaged = [c['stem'] for c in cells if c['state'] == 'closed' and not c.get('staged')]
    bad = (failed or guard_abort or any(c['state'] == 'unverifiable' for c in cells)
           or any(c.get('timing_missing') for c in cells) or (a.final and (open_cells or unstaged)))
    sys.exit(1 if bad else 0)


README = '''# KCBS-2 registered block {block_id}: four-channel I/Q recording (lossless)

Planned {start} to {end}. JL1EDU (Yokohama, `jl1edu-`) and 7L4IOU (Edogawa, `edo-`), each on 6140 and 3205 kHz,
`iq48` (signed 16-bit stereo, I on channel one and Q on channel two, 48 kHz), one file per recording cell (a cell is
at most 1,200 s on the block's clock grid; a reconnect starts a new file). Made by
`examples/dec05/m1-capture/pack_block.py`; `restore.py` is the copy in `data-dec04-capture`.

The block is a registered capture: the programme selection and the analysis are fixed by
`docs/M1-capture-plan-2026-12-05.md` and the specs next to `examples/dec05/m1-capture/`, and no window is trimmed
after the fact. `block.json` lists every cell found in the recording directory with its state, each channel's recorded
intervals and the gaps between them. Only the last commit of the branch carries the final README, `block.json` and
manifest; the small files of an earlier commit describe the stage at that moment.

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

## Gaps between cells (more than 5 s)

A cell's interval starts at its first packet timestamp minus the sample offset (the connect time where there is no
timestamp, 1 to 3 s earlier) and lasts `sample_pairs / 48000` s. The gaps listed are those between the cells that
are on this branch; `block.json` also holds the gaps between all recorded cells (see the notes for what caused them).

{gaps}

## Notes

{notes}

## Cells not on this branch, or with a problem

{problems}

## Cells

| cell | started (UTC) | seconds | parts | PCM SHA-256 | recorder error |
|---|---|---:|---:|---|---|
{rows}
'''


if __name__ == '__main__':
    main()
