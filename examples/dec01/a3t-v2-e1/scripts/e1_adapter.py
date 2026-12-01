"""E1 adapter: the frozen A3.1-T v2 gate on text-labelled broadcast role-0 frames (protocol.md, this folder).

    # registered run (needs both manifests and every pinned file committed): DEV captures
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2-e1/scripts/e1_adapter.py --arm dev --workers 3
    # code check on spent round-2 syn-dev sources (never DEV)
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3t-v2-e1/scripts/e1_adapter.py --arm syn --limit N --tag X

v2's code (pipelib.py, v2rule.py) is imported unchanged; only case construction is overridden.
* Group pass (once per group): truth gate on every TCX20 frame of the group's role 0, (a) with all true bytes (key
  audit; key failure = at least half of those frames fail, round 1's criterion) and (b) with a simulated mask whose
  j10 stays at mask 0 (seed zlib.crc32('E1/<arm>/<src>/<g>/role/0')), the whole-role operational truth arm.
* Instance = one group's role 0 at one m.  The 15 role-0 plaintext frames go into the role-1 slots of an empty group,
  which is all v2rule.CaseRun reads; v2 draws a simulated mask over j5..j10 (seed
  zlib.crc32('E1/<arm>/<src>/<g>/<m>/0')).  Block: a = 0..14, b = a..14, the first [a, b] holding exactly m TCX20 frames
  without ctx-HM, >= 2 scored cycles and >= 1 same-role pair; only TCX20 frames inside [a, b] exist for beams and gate.
  Scored cycle c in [a, b], c >= 1: target c non-transition TCX20, TRUE frame c-1 non-transition TCX20 decoding as a
  TCX spectrum frame (c-1 may be frame a-1, outside the block).
* Two width-5 beams over j5..j7 share the instance's mask: the adapter beam, scored against |x| of the true frame
  c-1 (80 ms earlier, same role), and the oracle beam, scored against |x| of the true frame c itself (the most
  truth-like wrong prefixes).  At m = 4 only, the adapter's width-25 beam too.  Every prefix of these beams goes
  through v2's strict gate (all 65,536 (j8, j9), j10 at mask 0, every TCX20 frame of the block).  For each wrong
  prefix with survivors: whether any survivor's evidence class differs from the truth's (S_distinct).
* Records are appended per instance.  A restart drops a partial last line, re-checks determinism on the last two
  complete records, and resumes.  An instance that raises is recorded as an error and the run continues.
"""
import argparse
import datetime
import json
import platform
import subprocess
import sys
import time
import traceback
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

V2_MANIFEST_SHA256 = '591ef08661a0b452b034082fd43de16711d553741cb3b918321bb929ebe486ab'
E1_MANIFEST = STUDY/'MANIFEST.sha256'
E1_FROZEN = ['examples/dec01/a3t-v2-e1/protocol.md',
             'examples/dec01/a3t-v2-e1/scripts/e1_adapter.py',
             'examples/dec01/a3t-v2-e1/scripts/e1_summarize.py',
             'examples/dec01/a3t-v2-e1/scripts/test_e1_summarize.py',
             'examples/dec01/a3t-v2/MANIFEST.sha256',
             'examples/nov28/blind-mask-benchmark/split.json',
             'examples/nov30/a3h/tcx20/results/wrong_key_check.json',
             'contrib/kcbsdrm/scripts/pair_analyze.py',
             'scripts/evs_candidates.py',
             'scripts/render_continuous.py',
             'scripts/build_evs_gcc_independent.py']
DEV = {'nov25-0448+0457-3205-hik': (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
                                    'keys_2026-11-25.npz'),
       'nov25-1246-6140-merged': (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz')}
PRIMARY = 'nov25-0448+0457-3205-hik'
PLAN = [(PRIMARY, 4), (PRIMARY, 7), (PRIMARY, 5), (PRIMARY, 6), ('nov25-1246-6140-merged', 4)]
SPLIT = ROOT/'examples/nov28/blind-mask-benchmark/split.json'
WRONG_KEY = ROOT/'examples/nov30/a3h/tcx20/results/wrong_key_check.json'
KEYED = np.arange(0, 32, 3)
READS = {}


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT)] + list(args), capture_output=True, text=True)


def committed_unmodified(rel):
    return (git('ls-files', '--error-unmatch', rel).returncode == 0 and git('cat-file', '-e', 'HEAD:' + rel).returncode
            == 0 and git('diff', '--quiet', 'HEAD', '--', rel).returncode == 0)


def e1_check(strict):
    cur = {e: v2pre.sha256(ROOT/e) if (ROOT/e).exists() else 'missing' for e in E1_FROZEN}
    if not E1_MANIFEST.exists():
        if strict:
            sys.exit('E1 is not frozen (%s missing)' % E1_MANIFEST)
        return dict(frozen=False, current=cur)
    want = dict(reversed(line.split('  ', 1)) for line in E1_MANIFEST.read_text().splitlines() if line.strip())
    bad = {e: dict(want=h, got=cur.get(e, v2pre.sha256(ROOT/e))) for e, h in want.items()
           if cur.get(e, v2pre.sha256(ROOT/e)) != h}
    missing = [e for e in E1_FROZEN if e not in want]
    uncommitted = [e for e in ['examples/dec01/a3t-v2-e1/MANIFEST.sha256'] + E1_FROZEN if not committed_unmodified(e)]
    v2man = v2pre.sha256(v2pre.MANIFEST)
    rec = dict(frozen=True, manifest_sha256=v2pre.sha256(E1_MANIFEST), mismatches=bad, missing=missing,
               uncommitted=uncommitted, v2_manifest_sha256=v2man)
    if strict and (bad or missing or uncommitted or v2man != V2_MANIFEST_SHA256):
        sys.exit('E1 preflight FAILED: %s' % json.dumps(rec, indent=1))
    return rec


# ---------------------------------------------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------------------------------------------

def note(name, kind):
    READS.setdefault(name, []).append(kind)


def registered_hashes():
    sp = json.loads(SPLIT.read_text())
    out, drops = {}, {}
    for c in sp['splits']['dev']['captures']:
        for i in c['inputs']:
            out[Path(i['path']).name] = i['sha256']
        out[Path(c['keys']['path']).name] = c['keys']['sha256']
        drops[c['id']] = set(int(x) for x in c['label_check']['dropped_counters'])
    return out, drops


def load_dev():
    """Hash every DEV file first and compare with split.json; parse only after all match.  Exclusions: round 1's
    wrong-key groups, split.json's label-check drops, counters with no key entry, role-0 keys not all CRC-supported."""
    ref, keys = ROOT/'contrib/kcbsdrm/reference', ROOT/'contrib/kcbsdrm/keys'
    reg, drops = registered_hashes()
    hashes = {}
    for cap, (dumps, keyf) in DEV.items():
        for name, folder in [(keyf, keys)] + [(d, ref) for d in dumps]:
            hashes[name] = v2pre.sha256(folder/name)
            note(name, 'sha256')
            if hashes[name] != reg.get(name):
                sys.exit('input %s does not match split.json (%s vs %s)' % (name, hashes[name], reg.get(name)))
    sys.path.insert(0, str(ROOT/'contrib/kcbsdrm/scripts'))
    sys.path.insert(0, str(ROOT/'scripts'))
    from pair_analyze import records, trim_loop, integrity, groups, counter
    from evs_candidates import group_frames_from_du
    bad = set(int(g) for g in json.loads(WRONG_KEY.read_text())['groups'])
    out, excl = {}, {}
    for cap, (dumps, keyf) in DEV.items():
        with np.load(keys/keyf) as z:
            note(keyf, 'np.load')
            ks = {int(c): (np.asarray(k, np.uint8), np.asarray(s, bool)) for c, k, s in
                  zip(z['counters'], z['ks'], z['crc_supported'])}
        seen, rows = set(), []
        e = dict(complete_groups=0, wrong_key_groups=0, label_check_dropped=0, no_key_entry=0,
                 role0_key_not_all_crc=0)
        for di, d in enumerate(dumps):
            r = trim_loop(records(ref/d)[0])[0]
            note(d, 'records() parse')
            du, good = integrity(r)[:2]
            for i in groups(du, good):
                c = counter(du, i)
                if c in seen:
                    continue
                seen.add(c)
                e['complete_groups'] += 1
                if c not in ks:
                    e['no_key_entry'] += 1
                    continue
                if c in bad:
                    e['wrong_key_groups'] += 1
                    continue
                if c in drops[cap]:
                    e['label_check_dropped'] += 1
                    continue
                k, s = ks[c]
                if not np.all(s[:11]):
                    e['role0_key_not_all_crc'] += 1
                    continue
                f = group_frames_from_du(du[i:i + 3]).copy()
                f[0::4, 1 + KEYED] ^= k[:11]
                rows.append((c, f[0::4].copy(), di))
        rows.sort(key=lambda t: t[0])
        e['groups_kept'] = len(rows)
        out[cap], excl[cap] = rows, e
    return out, hashes, excl


def load_syn(limit):
    from pipelib import load_source, POOLS
    out = {}
    for name in POOLS:
        G, _ = load_source(name)
        out[name] = [(g, G[g][0::4].copy(), 0) for g in range(len(G))][:limit or None]
    return out


# ---------------------------------------------------------------------------------------------------------------
# construction and measurement
# ---------------------------------------------------------------------------------------------------------------

def frame_info(tp, target):
    from pipelib import is_tcx20, NC
    R = tp.light(target, compact=NC)
    hm = tp.light(target, compact=1)['vals'][:, 9] != 0
    tcx = is_tcx20(target)
    nt = tcx & ((target[:, 1] >> 7) == 1)
    return R, hm, tcx, nt, nt & (R['kind'] == 1)


def make_case(info, src, g, target, m):
    R, hm, tcx, nt, ok = info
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
                        ref=np.abs(R['x'][sc - 1].astype(np.float64)),
                        oracle_ref=np.abs(R['x'][sc].astype(np.float64)),
                        n_tcx=int(len(tc)), n_sc=int(len(sc)), n_self=int(len(selfp)), block=(a, b),
                        block_len=b - a + 1, mixed=bool(len(tc) < b - a + 1), n_gate_block=m,
                        n_gate_role=int(gate.sum()), n_hm_block=int((tcx & hm)[a:b + 1].sum()),
                        n_transition_block=int((tcx & ~nt)[a:b + 1].sum()), ref_outside_block=bool(sc[0] - 1 < a))
    return None


def group_record(tp, info, src, g, target, di, arm):
    """Whole-role truth arms on every TCX20 frame of role 0."""
    from v2rule import CaseRun
    from pipelib import canonical, NC
    R, hm, tcx, nt, ok = info
    tc = np.where(tcx)[0]
    rec = dict(src=src, g=int(g), dump=int(di), n_tcx_role=int(len(tc)), n_gate_role=int((tcx & ~hm).sum()))
    if not len(tc):
        rec.update(role_a_fail_frames=0, role_b_fail_frames=0, key_fail=False)
        return rec
    grp = np.zeros((60, 33), np.uint8)
    grp[1::4] = target
    case = dict(grp=grp, tcx_cyc=tc, sc=np.zeros(0, int), selfp=np.zeros(0, int), ref=np.zeros((0, NC)))
    cr = CaseRun(tp, case, zlib.crc32(('E1/%s/%s/%d/role/0' % (arm, src, int(g))).encode()))
    fa = cr.frames(cr.gate_cyc, {j: cr.m[j] for j in range(5, 11)})
    ok_a = canonical(tp.light(fa, compact=1), fa)['ok']
    ok_b, nfail_b = cr.truth_gate()
    rec.update(role_a_fail_frames=int((~ok_a).sum()), role_b_fail_frames=int(nfail_b),
               key_fail=bool((~ok_a).sum()*2 >= len(tc)))
    return rec


def distinct_from_truth(cr, prefix, alive, tclass):
    """Does any gate survivor of `prefix` fall in an evidence class other than the truth's?"""
    if not len(alive):
        return False
    a = alive[:4096]
    c = np.zeros((len(a), 5), int)
    c[:, :3] = prefix
    c[:, 3], c[:, 4] = a >> 8, a & 255
    xa, D = cr.decode_used(c)
    q = (xa*D).astype(np.int16)
    for i in range(len(a)):
        if q[i].tobytes() + np.packbits(D[i]).tobytes() != tclass:
            return True
    return False


def run_instance(tp, case, seed, with_k25):
    from v2rule import CaseRun, run, score, n_gate, K_BEAM, K_WIDE
    from pipelib import canonical
    cr = CaseRun(tp, case, seed)
    if n_gate(cr) != case['n_gate_block']:
        raise AssertionError('n_gate %d != m %d' % (n_gate(cr), case['n_gate_block']))
    cro = CaseRun(tp, case, seed, ref=case['oracle_ref'])
    assert tuple(cro.m) == tuple(cr.m)
    truth = cr.truth
    tpre = tuple(truth[:3])
    fa = cr.frames(cr.gate_cyc, {j: cr.m[j] for j in range(5, 11)})
    ok_a = canonical(tp.light(fa, compact=1), fa)['ok']
    ok_b, nfail_b = cr.truth_gate()
    xa, D = cr.decode_used(np.array([truth], int))
    tclass = (xa[0]*D[0]).astype(np.int16).tobytes() + np.packbits(D[0]).tobytes()
    beams = dict(adapter_k5=cr.beam(K_BEAM)[0], oracle_k5=cro.beam(K_BEAM)[0])
    if with_k25:
        beams['adapter_k25'] = cr.beam(K_WIDE)[0]
    surv, dist = {}, {}
    for bl in beams.values():
        for p in bl:
            if p not in surv:
                alive = cr.enumerate(p)                 # the gate depends on frames and mask only, not on the ref
                surv[p] = int(len(alive))
                if p != tpre and len(alive):
                    dist[p] = distinct_from_truth(cr, p, alive, tclass)
    arms = {}
    for name, bl in beams.items():
        wrong = [p for p in bl if p != tpre]
        arms[name] = dict(truth_in_beam=tpre in bl, wrong=len(wrong), wrong_with_survivors=sum(surv[p] > 0 for p in wrong),
                          wrong_distinct=sum(bool(dist.get(p)) for p in wrong),
                          wrong_sharing_j5=sum(p[0] == tpre[0] for p in wrong),
                          wrong_sharing_j5_j6=sum(p[:2] == tpre[:2] for p in wrong),
                          beam=[list(p) for p in bl])
    out = run(cr)
    return dict(src=case['src'], g=case['g'], m=case['n_gate_block'], block=list(case['block']),
                block_len=case['block_len'], mixed=case['mixed'], n_tcx=case['n_tcx'], n_sc=case['n_sc'],
                n_self=case['n_self'], n_hm_block=case['n_hm_block'], n_transition_block=case['n_transition_block'],
                n_gate_role=case['n_gate_role'], ref_outside_block=case['ref_outside_block'],
                truth=list(truth), m10=int(cr.m[10]), truth_a_pass=bool(ok_a.all()), truth_b_pass=bool(ok_b),
                truth_b_fail_frames=int(nfail_b), truth_prefix_survivors=surv.get(tpre, cr.enumerate(tpre).size),
                survivors={'%d,%d,%d' % p: n for p, n in surv.items()}, arms=arms,
                v2=dict(decision=out['decision'], reason=out['reason'], widened=out['widened'],
                        j5_j8=out.get('j5_j8'), j9=out.get('j9'), j9_reason=out.get('j9_reason'),
                        outcome=score(out, truth)))


def enc(o):
    if hasattr(o, 'tolist'):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    return str(o)


def read_done(path, log):
    """Records already written; a partial last line is dropped (and logged)."""
    done, keep = {}, []
    if path.exists():
        lines = path.read_text().split('\n')
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                if i >= len(lines) - 2:
                    log['dropped_partial_line'] = True
                    continue
                raise
            keep.append(line)
            done[(r['src'], int(r['g'])) + ((r['m'],) if 'm' in r else ())] = r
        path.write_text(''.join(x + '\n' for x in keep))
    return done


def strip(r):
    return {k: v for k, v in r.items() if k != 'seconds'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', required=True, choices=['dev', 'syn'])
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, default=0, help='syn arm only: groups per source')
    ap.add_argument('--ms', default='4', help='syn arm only: m values')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    if a.arm == 'dev':
        if a.limit or a.tag or a.ms != '4':
            sys.exit('the registered DEV arm takes no --limit, --tag or --ms')
        pre2 = v2pre.check(strict=True)
        if pre2.get('manifest_sha256') != V2_MANIFEST_SHA256:
            sys.exit('v2 manifest is not the frozen 591ef086...')
        pre1 = e1_check(strict=True)
    else:
        if not a.tag:
            sys.exit('the syn arm needs --tag')
        pre2 = v2pre.check(strict=v2pre.MANIFEST.exists())
        pre1 = e1_check(strict=False)
    import pipelib
    from pipelib import TcxPool, PROBE_DIR
    import tcxprobe
    import v2rule
    loaded = dict(pipelib=pipelib.__file__, v2rule=v2rule.__file__, tcxprobe=tcxprobe.__file__)
    for k, p in dict(pipelib=V2/'pipelib.py', v2rule=V2/'v2rule.py', tcxprobe=PROBE_DIR/'tcxprobe.py').items():
        if Path(loaded[k]).resolve() != p.resolve():
            sys.exit('module %s loaded from %s, expected %s' % (k, loaded[k], p))
    out_dir = STUDY/'results'
    out_dir.mkdir(exist_ok=True)
    name = a.arm + (('-' + a.tag) if a.tag else '')
    rec_path, grp_path, run_path = (out_dir/('%s_records.jsonl' % name), out_dir/('%s_groups.jsonl' % name),
                                    out_dir/('%s_run.json' % name))
    log = json.loads(run_path.read_text()) if run_path.exists() else dict(arm=a.arm, starts=[])
    start = dict(utc=now(), argv=sys.argv, git_head=git('rev-parse', 'HEAD').stdout.strip(), preflight_v2=pre2,
                 preflight_e1=pre1, loaded_modules=loaded, numpy=np.__version__, python=platform.python_version())
    log['starts'].append(start)

    def save():
        run_path.write_text(json.dumps(log, indent=1, default=enc))
    save()
    done_g = read_done(grp_path, start)
    done_i = read_done(rec_path, start)
    t0 = time.time()
    with TcxPool(a.workers) as tp:
        if a.arm == 'dev':
            data, hashes, excl = load_dev()
            plan = PLAN
        else:
            data, hashes, excl = load_syn(a.limit), {}, {}
            plan = [(s, int(m)) for m in a.ms.split(',') for s in data]
        start.update(inputs_sha256=hashes, exclusions=excl, reads=READS, probe_sha256=v2pre.sha256(PROBE_DIR/'tcx_probe'))
        info = {(src, int(g)): frame_info(tp, t) for src, rows in data.items() for g, t, _ in rows}
        instances = {}
        for src, m in plan:
            lst = []
            for g, t, _ in data[src]:
                if make_case(info[(src, int(g))], src, g, t, m) is not None:
                    lst.append(int(g))
            instances['%s/m%d' % (src, m)] = lst
        start['plan'] = [dict(src=s, m=m, groups=len(data[s]), instances=len(instances['%s/m%d' % (s, m)]))
                         for s, m in plan]
        start['instances'] = instances
        start['groups'] = {src: [int(g) for g, _, _ in rows] for src, rows in data.items()}
        save()
        # determinism check on resume: recompute the last two complete instance records
        prev = [r for r in done_i.values() if 'error' not in r][-2:]
        if prev:
            rows = {(s, int(g)): (t, di) for s, rr in data.items() for g, t, di in rr}
            chk = []
            for r in prev:
                t, _ = rows[(r['src'], int(r['g']))]
                case = make_case(info[(r['src'], int(r['g']))], r['src'], r['g'], t, r['m'])
                seed = zlib.crc32(('E1/%s/%s/%d/%d/0' % (a.arm, r['src'], int(r['g']), r['m'])).encode())
                again = json.loads(json.dumps(run_instance(tp, case, seed, r['m'] == 4), default=enc))
                chk.append(dict(src=r['src'], g=r['g'], m=r['m'], identical=strip(again) == strip(r)))
            start['determinism_check'] = chk
            save()
            if not all(c['identical'] for c in chk):
                sys.exit('determinism check failed on resume: %s' % chk)
        with open(grp_path, 'a') as fg:
            for src, rows in data.items():
                for g, t, di in rows:
                    if (src, int(g)) in done_g:
                        continue
                    gr = group_record(tp, info[(src, int(g))], src, g, t, di, a.arm)
                    fg.write(json.dumps(gr, default=enc, allow_nan=False) + '\n')
                    fg.flush()
        with open(rec_path, 'a') as f:
            for src, m in plan:
                byg = {int(g): t for g, t, _ in data[src]}
                for g in instances['%s/m%d' % (src, m)]:
                    if (src, g, m) in done_i:
                        continue
                    t1 = time.time()
                    seed = zlib.crc32(('E1/%s/%s/%d/%d/0' % (a.arm, src, g, m)).encode())
                    try:
                        case = make_case(info[(src, g)], src, g, byg[g], m)
                        rec = run_instance(tp, case, seed, m == 4)
                    except Exception as x:  # recorded, never silently skipped
                        rec = dict(src=src, g=g, m=m, error=repr(x), trace=traceback.format_exc()[-2000:])
                    rec['seconds'] = round(time.time() - t1, 2)
                    f.write(json.dumps(rec, default=enc, allow_nan=False) + '\n')
                    f.flush()
                    if 'error' in rec:
                        print(m, src, g, 'ERROR', rec['error'], flush=True)
                    else:
                        ar = rec['arms']
                        print(m, src, g, 'adapter', ar['adapter_k5']['wrong_with_survivors'], 'oracle',
                              ar['oracle_k5']['wrong_with_survivors'],
                              'k25', ar.get('adapter_k25', {}).get('wrong_with_survivors'),
                              'a', rec['truth_a_pass'], 'b', rec['truth_b_pass'], rec['seconds'],
                              round(time.time() - t0), flush=True)
    start['finished_utc'] = now()
    start['seconds'] = round(time.time() - t0, 1)
    save()


if __name__ == '__main__':
    main()
