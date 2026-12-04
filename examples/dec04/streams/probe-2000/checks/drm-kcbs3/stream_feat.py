"""Decode the kcbs3 HLS run (byte-concatenated .ts) with ffmpeg and compute log-mel at 100 fps.
Placement: run of consecutive seq numbers placed at its first segment's PDT (converted to UTC)."""
import csv, datetime as dt, subprocess, threading, sys, numpy as np
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, SR, HOP

P = '/home/user/kcbs-drm/work/streams/probe-2000/streams/kcbs3/'
OUT = sys.argv[1]
rows = list(csv.DictReader(open(P + 'segments.csv')))
seq = np.array([int(r['seq']) for r in rows])
pdt = np.array([dt.datetime.strptime(r['program_date_time'], '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() for r in rows])
ext = np.array([float(r['extinf_s']) for r in rows])
runs = np.split(np.arange(len(seq)), np.where(np.diff(seq) != 1)[0] + 1)
assert len(runs) == 1, [len(r) for r in runs]
run = runs[0]
files = [P + 'index%d.ts' % s for s in seq[run]]

p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1', '-ar', str(SR),
                      '-f', 'f32le', 'pipe:1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

def feed():
    for f in files:
        with open(f, 'rb') as fh:
            p.stdin.write(fh.read())
    p.stdin.close()

th = threading.Thread(target=feed); th.start()
raw = p.stdout.read(); p.wait(); th.join()
x = np.frombuffer(raw, np.float32)
del raw
t0 = pdt[run[0]]
span = pdt[run[-1]] + ext[run[-1]] - t0
print('segments', len(files), 'decoded s', len(x) / SR, 'PDT span s', span, 'sum extinf', ext[run].sum())
print('t0 UTC', dt.datetime.utcfromtimestamp(t0).isoformat(), t0)
F = logmel(x)
print('frames', F.shape)
np.savez(OUT, F=F.astype(np.float16), t0=t0, fps=SR / HOP, decoded_s=len(x) / SR, span=span)
