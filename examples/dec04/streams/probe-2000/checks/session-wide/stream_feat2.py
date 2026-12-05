"""Decode one HLS stream (single seq run) and compute log-mel at 100 fps (copied from ../drm-kcbs3/stream_feat.py,
stream name as an argument). Usage: stream_feat2.py NAME OUT.npz"""
import csv, datetime as dt, subprocess, threading, sys, numpy as np
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
from feat import logmel, SR

P = '/home/user/kcbs-drm/work/streams/probe-2000/streams/%s/' % sys.argv[1]
rows = sorted(csv.DictReader(open(P + 'segments.csv')), key=lambda r: int(r['seq']))
seq = np.array([int(r['seq']) for r in rows])
pdt = np.array([dt.datetime.strptime(r['program_date_time'], '%Y-%m-%dT%H:%M:%S.%f%z').timestamp() for r in rows])
ext = np.array([float(r['extinf_s']) for r in rows])
assert (np.diff(seq) == 1).all()
files = [P + 'index%d.ts' % s for s in seq]
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'mpegts', '-i', 'pipe:0', '-vn', '-ac', '1', '-ar', str(SR),
                      '-f', 'f32le', 'pipe:1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
def feed():
    for f in files:
        with open(f, 'rb') as fh:
            p.stdin.write(fh.read())
    p.stdin.close()
th = threading.Thread(target=feed); th.start()
raw = p.stdout.read(); p.wait(); th.join()
x = np.frombuffer(raw, np.float32); del raw
t0 = pdt[0]; span = pdt[-1] + ext[-1] - t0
print(sys.argv[1], 'decoded s', len(x) / SR, 'PDT span s', span)
F = logmel(x)
np.savez(sys.argv[2], F=F.astype(np.float16), t0=t0, fps=100.0, decoded_s=len(x) / SR, span=span)
