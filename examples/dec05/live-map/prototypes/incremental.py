"""Scratch prototype: record-at-a-time transport with the salvage_msc_packets rules (single dump).

Reproduces salvage(..., transport_only=True) data_units for one dump using only a 4-record window,
and records at which record index each (counter, phase) DU becomes final (latency in records)."""
import sys, time, struct, io, json, shutil
from collections import deque
from contextlib import redirect_stdout
from pathlib import Path
import numpy as np
sys.path.insert(0, '/home/user/kcbs-drm/scripts')
from tail_fill_audit import crc
from salvage_msc_packets import PACKET_HEADERS, salvage

def parse(raw, index):
    if len(raw) != 728:
        return None
    p = [raw[q*182+1:q*182+180] for q in range(4)]
    good = [crc(raw[q*182:q*182+180]) == int.from_bytes(raw[q*182+180:q*182+182], 'big') for q in range(4)]
    du = b''.join(p)
    complete = all(good)
    if any(ok and raw[q*182] != PACKET_HEADERS[q] for q, ok in enumerate(good)):
        return None
    if complete and crc(du[:714]) != int.from_bytes(du[714:], 'big'):
        return None
    return dict(index=index, payload=p, packet_ok=good, du=du, phase=du[1] >> 4,
                counter=int.from_bytes(du[664:668], 'big'), complete=complete)

class Incremental:
    """Feed records in order; window of the last 4 records decides assignments exactly like salvage."""
    def __init__(self):
        self.win = deque(maxlen=4)
        self.assigned = {}   # record index -> set of (c, p)
        self.recs = {}
        self.n = 0
        self.final = {}      # (c,p) -> (du, finalized_at_record)
    def feed(self, rec):
        i = self.n; self.n += 1
        self.recs[i] = rec
        r = rec
        if r and r['phase'] == 0 and r['packet_ok'][0] and r['packet_ok'][3]:
            self.assigned.setdefault(i, set()).add((r['counter'], 0))
        # complete 0/1/2 ending at i
        if i >= 2:
            g = [self.recs.get(i-2), self.recs.get(i-1), r]
            if all(x and x['complete'] for x in g) and [x['phase'] for x in g] == [0, 1, 2]:
                c = g[0]['counter']
                for p in range(3):
                    self.assigned.setdefault(i-2+p, set()).add((c, p))
        # 0/1/2/0 block ending at i
        if i >= 3:
            b = [self.recs.get(i-3+k) for k in range(4)]
            if (all(x and x['packet_ok'][0] for x in b) and [x['phase'] for x in b] == [0, 1, 2, 0]
                    and b[0]['packet_ok'][3] and b[3]['packet_ok'][3]
                    and b[3]['counter'] == (b[0]['counter'] + 1) % (1 << 32)):
                c = b[0]['counter']
                for p in range(3):
                    self.assigned.setdefault(i-3+p, set()).add((c, p))
        # record i-3 can no longer gain candidates: finalize it
        self._finalize(i - 3, i)
        self.recs.pop(i - 4, None)
    def flush(self):
        for j in range(max(0, self.n - 3), self.n):
            self._finalize(j, self.n - 1)
    def _finalize(self, j, now):
        if j < 0: return
        cands = self.assigned.pop(j, set())
        r = self.recs.get(j)
        if len(cands) != 1 or not r or not r['complete']:
            return
        (c, p), = cands
        if (c, p) in self.final and self.final[(c, p)][0] != r['du']:
            self.final[(c, p)] = (None, now)   # conflict: quarantine
        else:
            self.final.setdefault((c, p), (r['du'], now))
        # earliest point at which assignment is certain (could be earlier for complete groups)

def tail_records(path):
    with open(path, 'rb') as f:
        while True:
            h = f.read(4)
            if len(h) < 4: return
            n, = struct.unpack('<I', h)
            raw = f.read(n)
            if len(raw) < n: return
            yield raw

path = Path(sys.argv[1])
inc = Incremental()
t0 = time.perf_counter()
cnt = 0
for k, raw in enumerate(tail_records(path)):
    inc.feed(parse(raw, k)); cnt += 1
inc.flush()
dt = time.perf_counter() - t0
units = {k: v for k, (v, _) in inc.final.items() if v is not None}
# batch reference
out = Path('/tmp/claude-0/s/874799866746/scratchpad/live-understand/transport/out/inc_ref')
if out.exists(): shutil.rmtree(out)
with redirect_stdout(io.StringIO()):
    salvage([path], out, transport_only=True)
z = np.load(out/'data_units.npz')
ref = {(int(c), int(p)): d.tobytes() for c, p, d in zip(z['counters'], z['phases'], z['du'])}
# latency: finalize record - source record, in records. For a DU of record j finalized at record now.
print(json.dumps(dict(records=cnt, s=dt, us_per_record=1e6*dt/cnt, incremental_dus=len(units), batch_dus=len(ref),
                      identical=units == ref), indent=1))
