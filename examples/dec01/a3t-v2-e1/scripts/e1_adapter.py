"""E1 adapter: the frozen A3.1-T v2 gate and pipeline on text-labelled role-0 frames (protocol.md, this folder).

    # registered run (needs both manifests and a committed protocol): DEV captures
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2-e1/scripts/e1_adapter.py --arm dev --workers 3
    # code check / descriptive diagnostic on spent round-2 syn-dev sources (never DEV)
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2-e1/scripts/e1_adapter.py --arm syn --limit N

How an instance is built (no change to v2's code; only case construction is overridden):
* Target = the 15 role-0 frames of one group, decrypted with the group's text key ks[0..10] (DEV) or as encoded
  (syn-dev).  They are placed in the role-1 slots of an otherwise empty 60-frame group, which is all that
  v2rule.CaseRun reads, so v2 draws a simulated random mask m5..m10 over their j5..j10 exactly as on syn-dev.
* Block for m: cycles are scanned a = 0..14, b = a..14 in that order; the first [a, b] that holds exactly m TCX20
  frames without ctx-HM, at least 2 scored cycles and at least 1 same-role pair is used.  Only the target's TCX20
  frames inside [a, b] exist for the beam and the gate (tcx_cyc).  Scored cycle c in [a, b], c >= 1: target frame c
  is non-transition TCX20 and the TRUE target frame c-1 is non-transition TCX20 decoding as a TCX spectrum frame;
  its reference is |x| of the true frame c-1 (80 ms earlier, same role).  Same-role pair (c, c+1): both inside
  [a, b], both non-transition TCX20.  No block: the instance does not exist at that m.
* Seed: zlib.crc32('E1/<arm>/<src>/<g>/<m>/<salt>'), salt 0.
Per instance and m, recorded: the k = 5 and k = 25 final beams; gate survivors of every prefix in either beam (all
65,536 (j8, j9), strict gate, every TCX20 frame of the block); truth arm (a) all six true mask bytes and truth arm (b)
j10 at mask 0; and the full v2 decision (v2rule.run) with its labelled outcome.  Output is appended per instance;
a restart resumes after the last complete record (records are deterministic per instance).
"""
import argparse
import json
import platform
import subprocess
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]
V2 = ROOT/'examples/dec01/a3t-v2/scripts'
sys.path.insert(0, str(V2))
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402
import preflight as v2pre  # noqa: E402

E1_MANIFEST = STUDY/'MANIFEST.sha256'
E1_FROZEN = ['examples/dec01/a3t-v2-e1/protocol.md', 'examples/dec01/a3t-v2-e1/scripts/e1_adapter.py',
             'examples/dec01/a3t-v2-e1/scripts/e1_summarize.py']
DEV = {'nov25-0448+0457-3205-hik': (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
                                    'keys_2026-11-25.npz'),
       'nov25-1246-6140-merged': (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz')}
WRONG_KEY = ROOT/'examples/nov30/a3h/tcx20/results/wrong_key_check.json'
KEYED = np.arange(0, 32, 3)
READS = {}


def e1_check(strict):
    if not E1_MANIFEST.exists():
        if strict:
            sys.exit('E1 is not frozen (%s missing)' % E1_MANIFEST)
        return dict(frozen=False, current={e: v2pre.sha256(ROOT/e) if (ROOT/e).exists() else 'missing'
                                           for e in E1_FROZEN})
    want = dict(reversed(line.split('  ', 1)) for line in E1_MANIFEST.read_text().splitlines() if line.strip())
    bad = {e: dict(want=h, got=v2pre.sha256(ROOT/e)) for e, h in want.items() if v2pre.sha256(ROOT/e) != h}
    missing = [e for e in E1_FROZEN if e not in want]
    if strict and (bad or missing):
        sys.exit('E1 preflight FAILED: %s %s' % (bad, missing))
    return dict(frozen=True, manifest_sha256=v2pre.sha256(E1_MANIFEST), mismatches=bad, missing=missing)


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, text=True)


def committed_unmodified(rel):
    return (git('ls-files', '--error-unmatch', rel).returncode == 0 and git('cat-file', '-e', 'HEAD:' + rel).returncode
            == 0 and git('diff', '--quiet', 'HEAD', '--', rel).returncode == 0)


# ---------------------------------------------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------------------------------------------

def note(name, kind):
    READS.setdefault(name, []).append(kind)


def load_dev():
    """DEV groups with all of ks[0..10] CRC-supported, minus the wrong-key groups.  Opens exactly the five DEV files
    named in DEV (the registered DEV files of examples/nov28/blind-mask-benchmark/split.json), each once to parse and
    once to hash, as round 2's dev_broadcast.py did."""
    sys.path.insert(0, str(ROOT/'contrib/kcbsdrm/scripts'))
    sys.path.insert(0, str(ROOT/'scripts'))
    from pair_analyze import records, trim_loop, integrity, groups, counter
    from evs_candidates import group_frames_from_du
    ref, keys = ROOT/'contrib/kcbsdrm/reference', ROOT/'contrib/kcbsdrm/keys'
    bad = set(int(g) for g in json.loads(WRONG_KEY.read_text())['groups'])
    out, hashes, excl = {}, {}, {}
    for cap, (dumps, keyf) in DEV.items():
        z = np.load(keys/keyf)
        note(keyf, 'np.load')
        hashes[keyf] = v2pre.sha256(keys/keyf)
        note(keyf, 'sha256')
        ks = {int(c): (np.asarray(k, np.uint8), np.asarray(s, bool)) for c, k, s in
              zip(z['counters'], z['ks'], z['crc_supported'])}
        seen, rows, nbad, nkey = set(), [], 0, 0
        for d in dumps:
            hashes[d] = v2pre.sha256(ref/d)
            note(d, 'sha256')
            r = trim_loop(records(ref/d)[0])[0]
            note(d, 'records() parse')
            du, good = integrity(r)[:2]
            for i in groups(du, good):
                c = counter(du, i)
                if c in seen or c not in ks:
                    continue
                seen.add(c)
                if c in bad:
                    nbad += 1
                    continue
                k, s = ks[c]
                if not np.all(s[:11]):
                    nkey += 1
                    continue
                f = group_frames_from_du(du[i:i + 3]).copy()
                f[0::4, 1 + KEYED] ^= k[:11]
                rows.append((c, f[0::4].copy()))
        rows.sort(key=lambda t: t[0])
        out[cap] = rows
        excl[cap] = dict(wrong_key_groups=nbad, role0_key_not_all_crc=nkey, instances_groups=len(rows))
    return out, hashes, excl


def load_syn(limit):
    """Role 0 of the spent round-2 syn-dev sources (code check / diagnostic only)."""
    from pipelib import load_source, POOLS
    out = {}
    for name in POOLS:
        G, _ = load_source(name)
        out[name] = [(g, G[g][0::4].copy()) for g in range(len(G))][:limit or None]
    return out


# ---------------------------------------------------------------------------------------------------------------
# instance construction
# ---------------------------------------------------------------------------------------------------------------

def make_case(tp, src, g, target, m):
    from pipelib import is_tcx20, NC
    R = tp.light(target, compact=NC)
    hm = tp.light(target, compact=1)['vals'][:, 9] != 0
    tcx = is_tcx20(target)
    nt = tcx & ((target[:, 1] >> 7) == 1)
    ok = nt & (R['kind'] == 1)
    gate = tcx & ~hm
    for a in range(15):
        for b in range(a, 15):
            if int(gate[a:b + 1].sum()) != m:
                continue
            sc = [c for c in range(max(a, 1), b + 1) if nt[c] and ok[c - 1]]
            selfp = [c for c in range(a, b) if nt[c] and nt[c + 1]]
            if len(sc) < 2 or len(selfp) < 1:
                continue
            tc = np.array([c for c in range(a, b + 1) if tcx[c]], int)
            grp = np.zeros((60, 33), np.uint8)
            grp[1::4] = target
            sc = np.array(sc, int)
            return dict(src=src, g=int(g), grp=grp, tcx_cyc=tc, sc=sc, selfp=np.array(selfp, int),
                        ref=np.abs(R['x'][sc - 1].astype(np.float64)), n_tcx=int(len(tc)), n_sc=int(len(sc)),
                        n_self=int(len(selfp)), mixed=bool(len(tc) < b - a + 1), block=(a, b),
                        n_gate_block=m, n_gate_role=int(gate.sum()))
    return None


def run_instance(tp, case, seed):
    from v2rule import CaseRun, run, score, eligible, K_BEAM, K_WIDE
    from pipelib import canonical
    cr = CaseRun(tp, case, seed)
    truth = cr.truth
    tpre = tuple(truth[:3])
    fa = cr.frames(cr.gate_cyc, {j: cr.m[j] for j in range(5, 11)})
    ok_a = canonical(tp.light(fa, compact=1), fa)['ok']
    ok_b, nfail_b = cr.truth_gate()
    b5, _ = cr.beam(K_BEAM)
    b25, _ = cr.beam(K_WIDE)
    surv = {}
    for p in list(b5) + [p for p in b25 if p not in b5]:
        surv[p] = int(len(cr.enumerate(p)))
    wrong5 = [p for p in b5 if p != tpre]
    wrong25 = [p for p in b25 if p != tpre]
    out = run(cr)
    return dict(src=case['src'], g=case['g'], m=case['n_gate_block'], block=list(case['block']),
                n_tcx=case['n_tcx'], n_sc=case['n_sc'], n_self=case['n_self'], n_hm=cr.n_hm,
                n_gate_role=case['n_gate_role'], eligible=eligible(case, cr), truth=list(truth), m10=int(cr.m[10]),
                truth_a_pass=bool(ok_a.all()), truth_a_fail_frames=int((~ok_a).sum()),
                truth_b_pass=bool(ok_b), truth_b_fail_frames=int(nfail_b),
                truth_in_k5=tpre in b5, truth_in_k25=tpre in b25,
                beams_k5=[list(p) for p in b5], beams_k25=[list(p) for p in b25],
                survivors={'%d,%d,%d' % p: n for p, n in surv.items()},
                wrong_k5_prefixes=len(wrong5), wrong_k5_with_survivors=sum(surv[p] > 0 for p in wrong5),
                wrong_k25_prefixes=len(wrong25), wrong_k25_with_survivors=sum(surv[p] > 0 for p in wrong25),
                truth_prefix_survivors=surv.get(tpre),
                v2=dict(decision=out['decision'], reason=out['reason'], widened=out['widened'],
                        j5_j8=out.get('j5_j8'), j9=out.get('j9'), j9_reason=out.get('j9_reason'),
                        n_classes=out['sel'].get('n_classes'), outcome=score(out, truth)))


def enc(o):
    if hasattr(o, 'tolist'):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    return str(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', required=True, choices=['dev', 'syn'])
    ap.add_argument('--ms', default='4,7,5,6', help='run order of m values (protocol: 4,7,5,6)')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, default=0, help='syn arm only: groups per source')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    ms = [int(x) for x in a.ms.split(',')]
    if a.arm == 'dev':
        pre2 = v2pre.check(strict=True)
        pre1 = e1_check(strict=True)
        if not committed_unmodified('examples/dec01/a3t-v2-e1/protocol.md'):
            sys.exit('E1 protocol must be committed and unmodified before the DEV arm runs')
        if ms != [4, 7, 5, 6] or a.limit or a.tag:
            sys.exit('the registered DEV arm runs --ms 4,7,5,6 with no --limit or --tag')
    else:
        pre2 = v2pre.check(strict=v2pre.MANIFEST.exists())
        pre1 = e1_check(strict=False)
    import pipelib  # noqa: F401  (puts the probe on sys.path)
    from pipelib import TcxPool, PROBE_DIR
    out_dir = STUDY/'results'
    out_dir.mkdir(exist_ok=True)
    name = '%s%s' % (a.arm, ('-' + a.tag) if a.tag else '')
    rec_path, run_path = out_dir/('%s_records.jsonl' % name), out_dir/('%s_run.json' % name)
    done = set()
    if rec_path.exists():
        for line in open(rec_path):
            if line.strip():
                r = json.loads(line)
                done.add((r['src'], r['g'], r['m']))
    log = dict(starts=[])
    if run_path.exists():
        log = json.loads(run_path.read_text())
    log['starts'].append(dict(resumed_after=len(done), preflight_v2=pre2, preflight_e1=pre1))
    t0 = time.time()
    counts = {}
    with TcxPool(a.workers) as tp:
        if a.arm == 'dev':
            data, hashes, excl = load_dev()
        else:
            data, hashes, excl = load_syn(a.limit), {}, {}
        with open(rec_path, 'a') as f:
            for m in ms:
                for src, rows in data.items():
                    key = '%s/m%d' % (src, m)
                    counts[key] = dict(groups=len(rows), instances=0, no_block=0)
                    for g, target in rows:
                        case = make_case(tp, src, g, target, m)
                        if case is None:
                            counts[key]['no_block'] += 1
                            continue
                        counts[key]['instances'] += 1
                        if (src, int(g), m) in done:
                            continue
                        t1 = time.time()
                        seed = zlib.crc32(('E1/%s/%s/%d/%d/0' % (a.arm, src, int(g), m)).encode())
                        rec = run_instance(tp, case, seed)
                        rec['seconds'] = round(time.time() - t1, 2)
                        f.write(json.dumps(rec, default=enc, allow_nan=False) + '\n')
                        f.flush()
                        print(m, src, g, 'w5', rec['wrong_k5_with_survivors'], 'w25', rec['wrong_k25_with_survivors'],
                              'a', rec['truth_a_pass'], 'b', rec['truth_b_pass'], rec['v2']['decision'],
                              rec['seconds'], round(time.time() - t0), flush=True)
    log.update(arm=a.arm, ms=ms, counts=counts, inputs_sha256=hashes, exclusions=excl, capture_reads=READS,
               probe_sha256=v2pre.sha256(PROBE_DIR/'tcx_probe'), numpy=np.__version__,
               python=platform.python_version(), last_seconds=round(time.time() - t0, 1))
    run_path.write_text(json.dumps(log, indent=1, default=enc))
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
