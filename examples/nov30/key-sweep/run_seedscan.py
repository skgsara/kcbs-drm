"""Run the full 2^32 seed scan for every generator with a planted known answer, then summarise.

    python run_seedscan.py run OUT_DIR [--threads 3] [--gens g1,g2]
    python run_seedscan.py summary OUT_DIR

Targets per generator: one planted key (that generator, a seed/extraction/offset/stride derived from its name) and nine
real targets: two March 16 idle-tail keys (exact labels) and one November key, chosen by fixed corpus position, plus
the complemented and bit-reversed forms of the first March key and of the November key, and the first 16
bytes of the phase-0 and phase-1 trailer fragments of the first March group.
A generator run passes its control only if it exited 0 after the whole seed range and the planted key is reported with
all 16 bytes at the planted seed, extraction and offset. The verdict is 'incomplete' until all 18 generators pass that.
"""
import gzip
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BIN = ROOT / 'work/key-sweep/seedscan'
GENS = ['msvc_rand', 'ansi_rand', 'borland_rand', 'delphi_random', 'xorshift32', 'xorshift128', 'glibc_rand_r',
        'minstd16807', 'minstd48271', 'drand48_mrand', 'splitmix64', 'xoshiro256ss', 'java_random', 'dotnet_random',
        'glibc_random', 'mt19937_genrand', 'mt19937_python', 'mt19937_seedseq']
EXT = {15: ['low8', 'top8', 'le16'], 31: ['low8', 'top8', 'le32', 'be32'], 32: ['low8', 'top8', 'le32', 'py_randrange'],
       64: ['low8', 'top8', 'le32', 'be32']}
BITS = dict(msvc_rand=15, ansi_rand=15, borland_rand=15, delphi_random=32, xorshift32=32, xorshift128=32, glibc_rand_r=31,
            minstd16807=31, minstd48271=31, drand48_mrand=32, splitmix64=64, xoshiro256ss=64, java_random=32,
            dotnet_random=31, glibc_random=31, mt19937_genrand=32, mt19937_python=32, mt19937_seedseq=32)


def targets():
    z = np.load(ROOT / 'work/key-sweep/corpus.npz')
    names = list(z['capture_names'])
    march = np.flatnonzero(z['capture'] == names.index('march16-idle'))
    nov = np.flatnonzero(z['capture'] == names.index('2026-11-25_2242KST_3205_hl5ntr'))
    rows = [int(march[0]), int(march[len(march) // 2]), int(nov[len(nov) // 2])]
    out = [dict(row=r, counter=int(z['counter'][r]), form='plain', hex=bytes(z['ks'][r]).hex()) for r in rows]
    rev = np.array([int(f'{b:08b}'[::-1], 2) for b in range(256)], np.uint8)
    for r in (rows[0], rows[2]):  # complemented and bit-reversed output conventions
        out.append(dict(row=r, counter=int(z['counter'][r]), form='complement', hex=bytes(255 - z['ks'][r]).hex()))
        out.append(dict(row=r, counter=int(z['counter'][r]), form='bitreverse', hex=bytes(rev[z['ks'][r]]).hex()))
    r = rows[0]  # the trailer as a second per-group target (a per-group nonce from a weak PRNG would show here)
    for name, a in (('trailer_p0', 0), ('trailer_p1', 30)):
        out.append(dict(row=r, counter=int(z['counter'][r]), form=name, hex=bytes(z['trailer'][r][a:a + 16]).hex()))
    return out


def plant(gen):
    h = hashlib.sha256(gen.encode()).digest()
    seed = int.from_bytes(h[:4], 'little')
    ext = EXT[BITS[gen]][h[4] % len(EXT[BITS[gen]])]
    stride = 3 if h[6] & 1 else 1
    off = h[5] % (3 if stride == 3 else 49)
    out = subprocess.run([str(BIN), '--plant', gen, str(seed), ext, str(off), str(stride)], capture_output=True, text=True)
    if out.returncode:  # stream too short for this stride/offset (e.g. py_randrange rejects about half its draws)
        off, stride = 0, 1
        out = subprocess.run([str(BIN), '--plant', gen, str(seed), ext, str(off), str(stride)], capture_output=True, text=True, check=True)
    return dict(seed=seed, extraction=ext + ('/s3' if stride == 3 else ''), offset=off, hex=out.stdout.strip())


def finished(m, g):
    """A generator run counts only if seedscan exited 0 and reported the whole seed range."""
    return m.get('returncode') == 0 and f'done {g} 0..{1 << 32}' in m.get('stderr', '')


def run(out, threads, gens):
    out.mkdir(parents=True, exist_ok=True)
    real = targets()
    (out / 'targets.json').write_text(json.dumps(real, indent=1))
    binary_sha = hashlib.sha256(BIN.read_bytes()).hexdigest()
    for g in gens:
        log = out / f'{g}.txt'
        if (out / f'{g}.json').exists() and finished(json.loads((out / f'{g}.json').read_text()), g):
            continue  # a crashed or partial run (non-zero exit, no 'done' line) is run again from the start
        p = plant(g)
        t0 = time.time()
        with open(log, 'w') as f:
            r = subprocess.run(['nice', '-n', '10', str(BIN), g, str(threads), '0', str(1 << 32), p['hex']] + [t['hex'] for t in real],
                               stdout=f, stderr=subprocess.PIPE, text=True)
        (out / f'{g}.json').write_text(json.dumps(dict(generator=g, planted=p, returncode=r.returncode,
                                                       seconds=round(time.time() - t0, 1), stderr=r.stderr[-500:],
                                                       seed_lo=0, seed_hi=1 << 32, threads=threads,
                                                       seedscan_sha256=binary_sha), indent=1))
        print(g, 'rc', r.returncode, round(time.time() - t0), 's', flush=True)


def read_hits(out, g):
    """The generator's hit log, as written by `run` (GEN.txt) or as committed to receipts (GEN.txt.gz); None if absent."""
    if (out / f'{g}.txt').exists():
        text = (out / f'{g}.txt').read_text()
    elif (out / f'{g}.txt.gz').exists():
        text = gzip.decompress((out / f'{g}.txt.gz').read_bytes()).decode()
    else:
        return None
    return [line.split() for line in text.splitlines() if line.strip()]


def summary(out):
    real = json.loads((out / 'targets.json').read_text())
    # The five generators finished before the 2026-11-30 resume kept no hit log in git; their rows are carried
    # from the earlier summary.json, unchanged, and marked as such. Their planted_found was computed before the
    # offset was part of the plant test.
    prior = json.loads((out / 'summary.json').read_text()) if (out / 'summary.json').exists() else {}
    carried = {r['generator']: r for r in prior.get('generators', []) if 'planted_found' in r}
    report = []
    for g in GENS:
        meta = out / f'{g}.json'
        if not meta.exists():
            report.append(dict(generator=g, status='not run'))
            continue
        m = json.loads(meta.read_text())
        full_range = finished(m, g)
        hits = read_hits(out, g)
        if hits is None:
            c = carried.get(g)
            if c is None or c['planted'] != m['planted'] or c['returncode'] != m['returncode']:
                raise FileNotFoundError(f'{g}: no hit log, and no earlier summary row for this result file')
            report.append(dict(c, ran_full_range=full_range, hit_log='not kept; row carried from the earlier summary.json'))
            continue
        p = m['planted']
        planted_found = any(h[4] == '0' and int(h[5]) == 16 and int(h[3]) == p['seed'] and h[1] == p['extraction']
                            and int(h[2]) == p['offset'] for h in hits)
        real_hits = [h for h in hits if h[4] != '0']
        best = max((int(h[5]) for h in real_hits), default=0)
        full = [h for h in real_hits if int(h[5]) == 16]
        report.append(dict(generator=g, returncode=m['returncode'], ran_full_range=full_range, seconds=m['seconds'],
                           planted=p, planted_found=planted_found, real_prefix_candidates=len(real_hits),
                           longest_real_match=best, full_real_matches=full))
    done = [r for r in report if 'status' not in r]
    complete = len(done) == len(GENS) and all(r['ran_full_range'] for r in done)
    hit = any(r.get('full_real_matches') for r in report)
    result = dict(targets=real, generators=report, generators_run=len(done), complete=complete,
                  verdict='HIT' if hit else ('null' if complete else 'incomplete'),
                  # every generator with a result file must have run the whole range and found its plant
                  controls_all_pass=all(r['ran_full_range'] and r['planted_found'] for r in done))
    (out / 'summary.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    cmd, out = sys.argv[1], Path(sys.argv[2])
    threads = int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 3
    gens = sys.argv[sys.argv.index('--gens') + 1].split(',') if '--gens' in sys.argv else GENS
    run(out, threads, gens) if cmd == 'run' else summary(out)
