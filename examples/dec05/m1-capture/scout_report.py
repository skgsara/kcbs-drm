#!/usr/bin/env python3
"""Scout report (examples/dec05/m1-capture/SCOUT.md): which band is open at which hour, from the files alone.

    work/venv311/bin/python examples/dec05/m1-capture/scout_report.py RAWDIR ROUND OUTDIR [--min-s 60] [--jobs 4]

For every RAWDIR/*-ROUND-*.wav (a recorder segment; one connection) it reports, as frozen in SCOUT.md:
  1. receipt fields (sample seconds, error);
  2. in-band power (|f| <= 5 kHz) over the median out-of-band floor (8 kHz <= |f| <= 20 kHz), Welch, in dB;
  3. for segments of at least --min-s seconds, one cold receiver pass (scripts/keyed_listen.py): CRC-valid data
     units per minute of the 150 possible, groups with data, complete groups, accepted keys, and the clear
     mode-byte mix of the units (mode_mix.classify).
Writes OUTDIR/report-ROUND.csv.  Nothing here is tuned; it says only which band is open when.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import welch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT/'scripts'))
import mode_mix  # noqa: E402
from group_key_audit import MODE_POSITIONS  # noqa: E402

PY = ROOT/'work/venv311/bin/python'
DU_PER_MIN = 150          # 50 groups/min x 3 phases
POS = np.array(MODE_POSITIONS)


def spectrum_db(wav):
    x, rate = sf.read(wav, dtype='float32', always_2d=True)
    z = (x[:, 0] + 1j*x[:, 1]).astype(np.complex64)
    f, p = welch(z, fs=rate, nperseg=4096, return_onesided=False)
    f = np.fft.fftshift(f)
    p = np.fft.fftshift(p)
    inband = p[np.abs(f) <= 5000].mean()
    floor = np.median(p[(np.abs(f) >= 8000) & (np.abs(f) <= 20000)])
    return float(10*np.log10(inband/floor))


def decode(wav, out):
    out.parent.mkdir(parents=True, exist_ok=True)         # keyed_listen creates OUT itself and refuses an existing one
    r = subprocess.run([str(PY), str(ROOT/'scripts/keyed_listen.py'), str(wav), str(out)],
                       capture_output=True, text=True, timeout=3600)
    Path(str(out) + '.log').write_text(r.stdout[-4000:] + '\n' + r.stderr[-4000:])
    if r.returncode:
        if not list(out.glob('rx/transport/data_units.npz')) and 'crc_valid_packets": 0' in r.stdout + r.stderr:
            return dict(decode='no-lock', data_units=0, du_share=0.0)     # the receiver ran and found no DRM service
        return dict(decode='failed', note=r.stderr.strip().splitlines()[-1][:120] if r.stderr.strip() else '')
    rep = json.loads((out/'report.json').read_text())
    z = np.load(Path(rep['transport'])/'data_units.npz')
    cls = mode_mix.classify(z['du'][:, POS]) if len(z['du']) else np.zeros((0, 20), np.uint8)
    tot = np.bincount(cls.ravel(), minlength=4)
    return dict(decode='ok', data_units=int(len(z['du'])), groups_with_data=rep['groups_with_data'],
                complete_groups=rep['complete_groups'], accepted_keys=rep['keys']['accepted'],
                words_acelp=int(tot[0]), words_hq=int(tot[1]), words_tcx20=int(tot[2]), words_other=int(tot[3]))


def one(args):
    wav, out_root, min_s = args
    try:
        rec = json.loads(Path(str(wav) + '.json').read_text())
    except (ValueError, OSError):                 # a recorder killed before it wrote its receipt: size the file instead
        try:
            info = sf.info(wav)
            secs = info.frames/info.samplerate
        except Exception:
            secs = max(0, wav.stat().st_size - 44)/(4*48000)
        rec = dict(sample_seconds=secs, error='no-receipt',
                   started_utc=wav.stem.split('-')[-1])
    row = dict(file=wav.name, channel='-'.join(wav.name.split('-')[:2]), start_utc=rec['started_utc'][:19],
               sample_s=round(rec['sample_seconds'], 1), error=(rec.get('error') or '')[:40])
    try:
        row['inband_db'] = round(spectrum_db(wav), 1)
    except Exception as e:                        # a truncated container: say so, keep going
        row['inband_db'] = ''
        row['error'] += f' spectrum:{type(e).__name__}'
    if rec['sample_seconds'] >= min_s:
        row.update(decode(wav, out_root/wav.stem))
        if row.get('data_units') is not None and rec['sample_seconds'] > 0:
            row['du_share'] = round(row['data_units']/(DU_PER_MIN*rec['sample_seconds']/60), 3)
    else:
        row['decode'] = 'skipped-short'
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('raw')
    ap.add_argument('round')
    ap.add_argument('out')
    ap.add_argument('--min-s', type=float, default=60)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    wavs = sorted(Path(a.raw).glob(f'*-{a.round}-*.wav'))
    with ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(one, [(w, out/'decode', a.min_s) for w in wavs]))
    cols = ['file', 'channel', 'start_utc', 'sample_s', 'inband_db', 'decode', 'data_units', 'du_share',
            'groups_with_data', 'complete_groups', 'accepted_keys', 'words_acelp', 'words_hq', 'words_tcx20',
            'words_other', 'error', 'note']
    with open(out/f'report-{a.round}.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print({k: r.get(k) for k in ('channel', 'start_utc', 'sample_s', 'inband_db', 'decode', 'du_share',
                                     'complete_groups', 'accepted_keys', 'words_acelp', 'words_hq', 'words_tcx20')})


if __name__ == '__main__':
    main()
