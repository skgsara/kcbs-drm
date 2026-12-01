"""Group the seed scan's long real-target lines into distinct events (added after review, 2026-12-01).

    python seedscan_events.py OUT.json

Lines in the hit logs are clumped: shift-equivalent seeds, reduced seed spaces and low-bit periodicity make one chance
match appear many times. An event is one (target, 16 stream bytes) pair; the 16 bytes of each line's window come from
`seedscan --plant`. Reads receipts/seedscan/GEN.txt.gz (the generators whose hit logs were kept) and needs the binary
at work/key-sweep/seedscan.
"""
import gzip
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_seedscan as rs  # noqa: E402

MIN = 5


def main(out):
    rows = {}
    for gz in sorted((HERE / 'receipts/seedscan').glob('*.txt.gz')):
        g = gz.name[:-len('.txt.gz')]
        events, lines = {}, 0
        for ln in gzip.decompress(gz.read_bytes()).decode().splitlines():
            h = ln.split()
            if not h or h[4] == '0' or int(h[5]) < MIN:
                continue
            lines += 1
            ext, stride = (h[1].split('/')[0], 3) if h[1].endswith('/s3') else (h[1], 1)
            w = subprocess.run([str(rs.BIN), '--plant', g, h[3], ext, h[2], str(stride)], capture_output=True, text=True,
                               check=True).stdout.strip()
            events.setdefault((h[4], w), int(h[5]))
        rows[g] = dict(lines_ge5=lines, events_ge5=len(events), events_ge6=sum(v >= 6 for v in events.values()))
    result = dict(min_bytes=MIN, generators=rows, logs=len(rows),
                  events_ge5=sum(r['events_ge5'] for r in rows.values()),
                  events_ge6=sum(r['events_ge6'] for r in rows.values()))
    Path(out).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != 'generators'}))


if __name__ == '__main__':
    main(sys.argv[1])
