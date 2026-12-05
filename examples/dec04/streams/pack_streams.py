#!/usr/bin/env python3
"""Stage the data branch `data-dec04-streams`: the December 4 streams probe (19:59-22:30 UTC), development data,
packed so that the matching in probe-2000.md can be re-run and the DRM and AM decoded again for 22:00-22:30 UTC.

    nice -n 19 python3 -I examples/dec04/streams/pack_streams.py STAGE_DIR

STAGE_DIR must not exist. Only work/streams/probe-2000/ is read. Layout:
  - keyed/<recording>/: the keyed listener's output for every 6140 kHz recording: keyed.flac (keyed.wav,
    lossless), keyed.192, keys.npz, report.json, and rx/*.json and rx/*.log (rx/rf/ and rx/transport/ are not
    packed).
  - amwav/: <recording>-line0 and -line-55 audio of every 6100 kHz recording (am_line.py output) as lossless FLAC,
    and every JSON in amwav/. The envelope and +88 Hz audio are not packed.
  - streams/kcbs3/ and streams/pyfm/: the hls_record.py folders (segments.csv and every .ts segment);
    streams/kcbs/: segments.csv and the first 20 segments (that stream carried only an idle floor).
  - iq/<recording>/: part-NN.flac (300 s parts of the 16-bit stereo 48 kHz I/Q), parts.json, receipt.json and
    timing.csv.gz, by the frozen pack_recording of examples/dec03/capture/pack_handoff.py (imported, unchanged),
    which checks each WAV's PCM SHA-256 and sample count against its receipt. Packed: every recording whose span
    overlaps 22:00:00-22:30:00 UTC by at least MIN_OVERLAP_S.
  - iq-receipts/: the receipt (.wav.json) of every recording in the probe, packed or not.
  - flac.json: for each FLAC that replaces a WAV in keyed/ and amwav/, the WAV's rate, frames and PCM SHA-256.
  - restore.py (the copy on data-dec04-capture), restore_probe.py (rebuilds a probe directory for
    analyse_probe.py, session_search.py, drm_lag_cluster.py and the checks), README.md, .gitignore,
    MANIFEST.sha256.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/capture'))
from pack_handoff import digest, pack_recording  # noqa: E402

PROBE = ROOT/'work/streams/probe-2000'
PROBE_RESTORE = Path(__file__).resolve().parent/'restore_probe.py'
RESTORE_REF = 'origin/data-dec04-capture:restore.py'  # git show; fetch that branch by name first
SPAN = (datetime(2026, 12, 4, 22, 0, tzinfo=timezone.utc), datetime(2026, 12, 4, 22, 30, tzinfo=timezone.utc))
MIN_OVERLAP_S = 60  # keeps the two short Edogawa files (110 and 117 s); drops the JL1EDU files ending 22:00:54
AM_LINES = ['line0', 'line-55']
KCBS_SAMPLE = 20


def pcm_digest(wav):
    h, n = sha256(), 0
    with sf.SoundFile(str(wav)) as f:
        rate, ch = f.samplerate, f.channels
        while True:
            b = f.read(1 << 18, dtype='int16', always_2d=True)
            if not len(b):
                break
            h.update(b.astype('<i2', copy=False).tobytes())
            n += len(b)
    return dict(rate=rate, channels=ch, frames=n, pcm_sha256=h.hexdigest())


def to_flac(wav, flac):
    info = sf.info(str(wav))
    if info.subtype != 'PCM_16':
        raise SystemExit(f'{wav}: {info.subtype}, not PCM_16')
    x, rate = sf.read(str(wav), dtype='int16', always_2d=True)
    flac.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(flac), x, rate, subtype='PCM_16', format='FLAC')
    src, back = pcm_digest(wav), pcm_digest(flac)
    if src != back:
        raise SystemExit(f'{flac}: FLAC PCM differs from {wav}')
    return src


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def overlap_s(receipt):
    t0 = datetime.fromisoformat(receipt['started_utc'])
    t1 = t0 + timedelta(seconds=receipt['sample_pairs']/receipt['sample_rate_hz'])
    return max(0.0, (min(t1, SPAN[1]) - max(t0, SPAN[0])).total_seconds())


def main():
    stage = Path(sys.argv[1])
    stage.mkdir(parents=True, exist_ok=False)
    flac = {}
    # keyed DRM renders
    for kd in sorted(p for p in (PROBE/'keyed').iterdir() if p.is_dir()):
        out = stage/'keyed'/kd.name
        if (kd/'keyed.wav').exists():
            flac[f'keyed/{kd.name}/keyed.flac'] = to_flac(kd/'keyed.wav', out/'keyed.flac')
        for f in ['keyed.192', 'keys.npz', 'report.json']:
            if (kd/f).exists():
                copy(kd/f, out/f)
        for p in sorted((kd/'rx').glob('*.json')) + sorted((kd/'rx').glob('*.log')):
            copy(p, out/'rx'/p.name)
    # AM line audio
    for p in sorted((PROBE/'amwav').glob('*.json')):
        copy(p, stage/'amwav'/p.name)
    for line in AM_LINES:
        for wav in sorted((PROBE/'amwav').glob(f'*-{line}.wav')):
            flac[f'amwav/{wav.stem}.flac'] = to_flac(wav, stage/'amwav'/f'{wav.stem}.flac')
    # streams
    for name in ['kcbs3', 'pyfm', 'kcbs']:
        sd = PROBE/'streams'/name
        copy(sd/'segments.csv', stage/'streams'/name/'segments.csv')
        segs = sorted(sd.glob('*.ts'))
        for p in (segs[:KCBS_SAMPLE] if name == 'kcbs' else segs):
            copy(p, stage/'streams'/name/p.name)
    # I/Q
    rows = []
    for rj in sorted((PROBE/'iq').glob('*.wav.json')):
        copy(rj, stage/'iq-receipts'/rj.name)
        receipt = json.loads(rj.read_text())
        ov = overlap_s(receipt)
        if ov < MIN_OVERLAP_S:
            continue
        wav = Path(str(rj)[:-len('.json')])
        name = wav.stem
        r = pack_recording(wav, stage/'iq'/name)
        r['recording'] = f'iq/{name}'
        r['overlap_s'] = round(ov)
        rows.append(r)
    (stage/'flac.json').write_text(json.dumps(flac, indent=1, sort_keys=True) + '\n')
    (stage/'restore.py').write_bytes(subprocess.run(['git', '-C', str(ROOT), 'show', RESTORE_REF], check=True,
                                                    capture_output=True).stdout)
    shutil.copy2(PROBE_RESTORE, stage/'restore_probe.py')
    (stage/'.gitignore').write_text('*.wav\n')
    table = '\n'.join(f'| `{r["recording"]}` | {r["started"]} | {r["seconds"]} | {r["overlap_s"]} | {r["parts"]} | '
                      f'`{r["pcm"]}…` |' for r in rows)
    rest_gb = round(sum(w.stat().st_size for w in (PROBE/'iq').glob('*.wav')
                        if not (stage/'iq'/w.stem).is_dir())/1e9, 1)
    (stage/'README.md').write_text(README.format(table=table, n_iq=len(rows), min_ov=MIN_OVERLAP_S, rest_gb=rest_gb))
    lines = sorted(f'{digest(p)}  {p.relative_to(stage)}' for p in stage.rglob('*')
                   if p.is_file() and p.name != 'MANIFEST.sha256')
    (stage/'MANIFEST.sha256').write_text('\n'.join(lines) + '\n')
    print(json.dumps(dict(stage=str(stage), iq=[r['recording'] for r in rows], flac=len(flac),
                          files=len(lines), restore_sha256=digest(stage/'restore.py'))))


README = '''# The December 4 streams probe, 19:59–22:30 UTC (2026-12-04 to 05)

Made by `examples/dec04/streams/pack_streams.py` on branch `claude/keen-tesla-rkap43`. Development data: the
recordings behind [probe-2000.md](../../tree/main/examples/dec04/streams/probe-2000.md), which found the DRM
carrying the KCBS-3 stream's programme near-live at 22:00–22:26 UTC (07:00–07:26 KST). Nothing here is
registered, and none of it may serve as fresh data for a confirmatory test.

## What is here

- `keyed/<recording>/`: the keyed listener's output for every 6140 kHz recording on JL1EDU (Yokohama,
  `jl1edu-`) and 7L4IOU (Edogawa, `edo-`): `keyed.flac` (the 32 kHz `keyed.wav`, lossless), `keyed.192`,
  `keys.npz`, `report.json`, and the receiver's `rx/*.json` and `rx/*.log`. `rx/rf/` and `rx/transport/` are not
  packed.
- `amwav/`: the 6100 kHz AM audio from `am_line.py` on the carrier line (`-line0`) and at −55 Hz (`-line-55`), 12 kHz,
  as lossless FLAC, for every 6100 kHz recording, with all the JSON. The envelope and +88 Hz audio are not packed;
  they can be rebuilt from the I/Q where it is packed.
- `streams/`: the Koryo Front HLS captures made by `hls_record.py`: `kcbs3/` and `pyfm/` in full (`segments.csv` with
  each segment's program date-time and receipt time, and every `.ts`), `kcbs/` as `segments.csv` and its first 20
  segments, because that stream carried only an idle floor all night.
- `iq/<recording>/`: the raw I/Q of the {n_iq} recordings (6140 and 6100 kHz, both receivers) that overlap
  22:00–22:30 UTC by at least {min_ov} s: `part-NN.flac` (300 s parts of the signed 16-bit stereo I/Q at 48 kHz),
  `parts.json`, `receipt.json` (the recorder's receipt) and `timing.csv.gz` (packet timing). The rest of the
  probe's I/Q ({rest_gb} GB as WAV) was not packed.
- `iq-receipts/`: every recording's receipt, packed or not, so that the whole session's timing is on record.
- `flac.json`: for every FLAC in `keyed/` and `amwav/`, the original WAV's rate, frames and PCM SHA-256.
- `restore.py` (as on `data-dec04-capture`) and `restore_probe.py`.

## Rebuilding the probe directory

```sh
python restore_probe.py OUT
```

writes `OUT/keyed/<recording>/keyed.wav`, `OUT/amwav/*.wav`, `OUT/streams/`, every recording's receipt as
`OUT/iq/<recording>.wav.json`, and `OUT/iq/<recording>.wav` with `.wav.timing.csv` for the packed I/Q, checking
every PCM SHA-256 against `flac.json` or the receipt. `session_search.py`'s AM modes find segments through
`iq/*.wav`, so on a restored directory they cover only the packed I/Q (21:50–22:30 UTC) unless that glob is
changed. `OUT` then has the
layout of `work/streams/probe-2000/` that `analyse_probe.py`, `session_search.py`, `drm_lag_cluster.py` and the
scripts in `probe-2000/checks/` read (only the line0 and −55 Hz AM audio, and I/Q for 22:00–22:30 only).
One I/Q recording alone: `python restore.py iq/<recording> <recording>.wav`.

`MANIFEST.sha256` covers every file except itself.

| recording | started (UTC) | seconds | overlap with 22:00–22:30 (s) | parts | PCM SHA-256 |
|---|---|---:|---:|---:|---|
{table}
'''


if __name__ == '__main__':
    main()
