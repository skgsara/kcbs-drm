#!/usr/bin/env python3
"""Record public live HLS radio streams segment by segment, keeping each segment's
EXT-X-PROGRAM-DATE-TIME and the local receive time (receive-only; development data).

    python3 -I hls_record.py OUTDIR UNTIL_ISO_UTC name=URL [name=URL ...]

Each stream gets OUTDIR/<name>/ with the raw .ts segments and segments.csv
(seq, program_date_time, extinf_s, received_utc, bytes, sha256). Segments are fetched with curl.
"""
import csv, datetime as dt, hashlib, os, subprocess, sys, time
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'

def get(url, timeout=20):
    r = subprocess.run(['curl', '-s', '-f', '-A', UA, '--max-time', str(timeout), url], capture_output=True)
    return r.stdout if r.returncode == 0 else None

def parse(m3u8):
    out, pdt, dur = [], None, None
    seq = None
    for ln in m3u8.decode('utf-8', 'replace').splitlines():
        ln = ln.strip()
        if ln.startswith('#EXT-X-MEDIA-SEQUENCE:'): seq = int(ln.split(':', 1)[1])
        elif ln.startswith('#EXTINF:'): dur = float(ln.split(':', 1)[1].rstrip(','))
        elif ln.startswith('#EXT-X-PROGRAM-DATE-TIME:'): pdt = ln.split(':', 1)[1]
        elif ln and not ln.startswith('#'):
            out.append((seq, pdt, dur, ln)); seq = None if seq is None else seq + 1; pdt = dur = None
    return out

def main():
    outdir, until = sys.argv[1], dt.datetime.fromisoformat(sys.argv[2].replace('Z', '+00:00'))
    streams = dict(a.split('=', 1) for a in sys.argv[3:])
    seen = {n: set() for n in streams}
    writers = {}
    for n in streams:
        os.makedirs(f'{outdir}/{n}', exist_ok=True)
        f = open(f'{outdir}/{n}/segments.csv', 'a', newline='')
        w = csv.writer(f)
        if f.tell() == 0: w.writerow(['seq', 'program_date_time', 'extinf_s', 'received_utc', 'bytes', 'sha256', 'url'])
        writers[n] = (f, w)
    while dt.datetime.now(dt.timezone.utc) < until:
        for n, url in streams.items():
            pl = get(url, 10)
            if pl is None: continue
            for seq, pdt, dur, seg in parse(pl):
                key = seg.rsplit('/', 1)[-1]
                if key in seen[n]: continue
                data = get(seg)
                if data is None: continue
                seen[n].add(key)
                with open(f'{outdir}/{n}/{key}', 'wb') as g: g.write(data)
                f, w = writers[n]
                w.writerow([seq, pdt, dur, dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds'),
                            len(data), hashlib.sha256(data).hexdigest(), seg]); f.flush()
        time.sleep(2)

if __name__ == '__main__':
    main()
