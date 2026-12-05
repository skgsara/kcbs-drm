#!/usr/bin/env python3
"""Decode one recorded HLS stream (hls_record.py layout) into a mono WAV on its program-date-time (PDT)
clock, like ../reflabel/ref_audio.py, but tolerating sequence gaps: each unbroken run of segments is
decoded on its own (segments fed back to back to one ffmpeg, as ref_audio.py does) and placed at its
first segment's PDT; samples between runs are zero, so no alignment can form there.

    python ref_runs.py STREAM_DIR FROM_UTC TO_UTC OUT.wav [--rate 32000]

OUT.json records t0 (PDT epoch of sample 0), the runs, and for each run its decoded length against its
PDT span. With one run the samples equal ref_audio.py's output for the same span.
"""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import threading

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'reflabel'))
from ref_audio import epoch  # noqa: E402


def decode(files, rate):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1',
                          '-ar', str(rate), '-f', 'f32le', 'pipe:1'],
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
    return np.frombuffer(raw, np.float32)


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
    sel = sel[[(d/f'index{s}.ts').exists() for s in seq[sel]]]
    runs, cur = [], [sel[0]]
    for i in sel[1:]:
        if seq[i] == seq[cur[-1]] + 1:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    t0 = float(pdt[sel[0]])
    end = float(pdt[sel[-1]] + ext[sel[-1]])
    y = np.zeros(int(np.ceil((end - t0) * a.rate)) + a.rate, np.float32)
    meta_runs = []
    for r in runs:
        x = decode([d/f'index{s}.ts' for s in seq[r]], a.rate)
        q = int(round((pdt[r[0]] - t0) * a.rate))
        n = min(len(x), len(y) - q)
        if n > 0:
            y[q:q + n] = x[:n]
        span = float(pdt[r[-1]] + ext[r[-1]] - pdt[r[0]])
        meta_runs.append(dict(first_seq=int(seq[r[0]]), last_seq=int(seq[r[-1]]), segments=len(r),
                              t0=float(pdt[r[0]]), offset_samples=q, decoded_s=len(x)/a.rate, pdt_span_s=span))
    last = max(m['offset_samples'] + int(round(m['decoded_s']*a.rate)) for m in meta_runs)
    y = y[:last]
    sf.write(a.out, y, a.rate, subtype='FLOAT')
    meta = dict(stream_dir=str(d), t0=t0, rate=a.rate, samples=int(len(y)), runs=meta_runs,
                gaps=len(runs) - 1)
    Path(a.out + '.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(json.dumps(dict(t0=t0, samples=len(y), runs=len(runs))))


if __name__ == '__main__':
    main()
