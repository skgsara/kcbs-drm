#!/usr/bin/env python3
"""Decode one recorded HLS stream (hls_record.py layout) into a continuous mono WAV on its
program-date-time (PDT) clock (development data only).

    python ref_audio.py STREAM_DIR FROM_UTC TO_UTC OUT.wav [--rate 32000]

FROM_UTC/TO_UTC are ISO times on the PDT clock. The segments of one unbroken sequence run
covering [FROM, TO] are fed to ffmpeg back to back, as the probe's checks did (the decoded length
equals the PDT span there). OUT.json records t0, the PDT epoch of the WAV's first sample, so
sample n sits at PDT t0 + n / rate.
"""
import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import subprocess
import threading

import numpy as np
import soundfile as sf


def epoch(s):
    s = s.replace('Z', '+00:00')
    for f in ('%Y-%m-%dT%H:%M:%S.%f%z', '%Y-%m-%dT%H:%M:%S%z'):
        try:
            return dt.datetime.strptime(s, f).timestamp()
        except ValueError:
            pass
    return dt.datetime.fromisoformat(s).timestamp()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stream_dir')
    ap.add_argument('t_from')
    ap.add_argument('t_to')
    ap.add_argument('out')
    ap.add_argument('--rate', type=int, default=32000)
    a = ap.parse_args()
    d = Path(a.stream_dir)
    rows = sorted(csv.DictReader(open(d/'segments.csv')), key=lambda r: int(r['seq']))
    seq = np.array([int(r['seq']) for r in rows])
    pdt = np.array([epoch(r['program_date_time']) for r in rows])
    ext = np.array([float(r['extinf_s']) for r in rows])
    lo, hi = epoch(a.t_from), epoch(a.t_to)
    i0 = max(int(np.searchsorted(pdt, lo, 'right')) - 1, 0)
    i1 = int(np.searchsorted(pdt, hi, 'left'))
    sel = np.arange(i0, min(i1 + 1, len(rows)))
    assert (np.diff(seq[sel]) == 1).all(), 'sequence gap inside the window'
    files = [d/f'index{s}.ts' for s in seq[sel]]
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1',
                          '-ar', str(a.rate), '-f', 'f32le', 'pipe:1'],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def feed():
        for f in files:
            p.stdin.write(f.read_bytes())
        p.stdin.close()
    th = threading.Thread(target=feed)
    th.start()
    raw = p.stdout.read()
    p.wait()
    th.join()
    x = np.frombuffer(raw, np.float32)
    span = pdt[sel[-1]] + ext[sel[-1]] - pdt[sel[0]]
    sf.write(a.out, x, a.rate, subtype='FLOAT')
    meta = dict(stream_dir=str(d), t0=float(pdt[sel[0]]), rate=a.rate, samples=int(len(x)),
                decoded_s=len(x)/a.rate, pdt_span_s=float(span), first_seq=int(seq[sel[0]]),
                last_seq=int(seq[sel[-1]]), segments=int(len(sel)))
    Path(a.out + '.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(json.dumps(meta))


if __name__ == '__main__':
    main()
