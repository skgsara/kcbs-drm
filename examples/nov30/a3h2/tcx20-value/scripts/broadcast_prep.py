"""Step 1b: DEV broadcast streams for Q4 (role 0 exactly known), gate classes and wrong values for role 0.

    python3 work/a3h2/tcx20-value/scripts/broadcast_prep.py

Reads each DEV dump and key file ONCE (bytes read once; SHA-256 and parse from the same buffer) and logs the reads.
Keeps unique counters whose ks[0..10] are all CRC-supported, minus the 11 groups flagged in
work/a3h/tcx20/results/wrong_key_check.json.  Per capture, the kept groups are concatenated in counter order
(role-0 frames decrypted with ks[0..10]; roles 1-3 left as received: they are erased in every Q4 arm).
Gate classes / draws for role 0 only (plan.plan_stream).  Writes cache/bcast_<capture>.npz and
results/broadcast_prep.json.  No TEST capture, sealed file or March dump is touched.
"""
import collections
import io
import json
import struct
import sys
import time

from common import CACHE, RESULTS, ROOT, KEYED, TcxPool, jdump, sha256_bytes
import numpy as np
from plan import plan_stream

sys.path.insert(0, str(ROOT / 'contrib/kcbsdrm/scripts'))
sys.path.insert(0, str(ROOT / 'scripts'))
from pair_analyze import trim_loop, integrity, groups, counter  # noqa: E402
from evs_candidates import group_frames_from_du  # noqa: E402

REF = ROOT / 'contrib/kcbsdrm/reference'
KEYS = ROOT / 'contrib/kcbsdrm/keys'
DEV = {   # DEV only
    'nov25-0448+0457-3205-hik': (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
                                 'keys_2026-11-25.npz'),
    'nov25-1246-6140-merged': (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz'),
}
READS = collections.Counter()


def read_once(path):
    b = path.read_bytes()
    READS[path.name] += 1
    return b


def records_from_bytes(d):
    """pair_analyze.records on an in-memory buffer (same logic)."""
    out, i = [], 0
    while i + 4 <= len(d):
        n = struct.unpack_from('<I', d, i)[0]
        if n == 0 or n > 8192:
            raise ValueError('bad length %d at offset %d' % (n, i))
        if i + 4 + n > len(d):
            break
        if n == 728:
            out.append(d[i + 4:i + 4 + n])
        i += 4 + n
    return np.frombuffer(b''.join(out), np.uint8).reshape(-1, 728)


def main():
    t0 = time.time()
    wrong = set(int(k) for k in json.loads((ROOT / 'work/a3h/tcx20/results/wrong_key_check.json').read_text())['groups'])
    rec = dict(study='a3h2-tcx20-value broadcast prep', inputs_sha256={}, captures={},
               excluded_wrong_key_groups=sorted(wrong))
    with TcxPool(2) as pool:
        for cap, (dumps, keyf) in DEV.items():
            kb = read_once(KEYS / keyf)
            rec['inputs_sha256'][keyf] = sha256_bytes(kb)
            z = np.load(io.BytesIO(kb))
            ks = {int(c): (k, s) for c, k, s in zip(z['counters'], z['ks'], z['crc_supported'])}
            seen, rows = set(), []
            for dname in dumps:
                db = read_once(REF / dname)
                rec['inputs_sha256'][dname] = sha256_bytes(db)
                r = trim_loop(records_from_bytes(db))[0]
                du, good = integrity(r)[:2]
                for i in groups(du, good):
                    c = counter(du, i)
                    if c in seen or c not in ks:
                        continue
                    seen.add(c)
                    rows.append((c, group_frames_from_du(du[i:i + 3]).copy(), ks[c][0], ks[c][1]))
            rows.sort(key=lambda t: t[0])
            keep = [t for t in rows if np.all(t[3][:11]) and t[0] not in wrong]
            n_wrong = sum(1 for t in rows if np.all(t[3][:11]) and t[0] in wrong)
            F = []
            for c, g, k, s in keep:
                g = g.copy()
                g[0::4, 1 + KEYED] ^= np.asarray(k[:11], np.uint8)
                F.append(g)
            frames = np.concatenate(F)
            counters = np.array([t[0] for t in keep])
            gaps = int((np.diff(counters) != 1).sum())
            out, info = plan_stream(pool, frames, cap, roles9=[0], roles10=[0], xroles=(0,))
            out['frames'] = frames
            out['counters'] = counters
            np.savez_compressed(CACHE / f'bcast_{cap}.npz', **out)
            n = out['n']
            role = np.arange(n) % 4
            t0r = out['tcx'] & (role == 0)
            rec['captures'][cap] = dict(
                groups_unique_with_keys=len(rows), groups_kept=len(keep), wrong_key_groups_excluded=n_wrong,
                splices_at_counter_gaps=gaps, role0_frames=int((role == 0).sum()), role0_tcx20=int(t0r.sum()),
                role0_tcx20_share=float(t0r.sum() / (role == 0).sum()),
                role0_hq_share=float((out['hq'] & (role == 0)).sum() / (role == 0).sum()),
                role0_tcx20_failing_truth_gate=int((t0r & ~out['truth_gate_ok']).sum()),
                role0_tcx20_lsb_reaches_j10=float(out['lsb_reach'][t0r].mean()),
                j10gate_changes_absx_share_role0=[float(out['xchg_j10gate'][d][t0r].mean()) for d in range(len(out['xchg_j10gate']))],
                gate_class=info['gate_class'], gate_pinned_d0=info['gate_pinned_d0'],
                perframe_pass_wrong_value=info['perframe_pass_wrong_value'])
            print(cap, rec['captures'][cap], round(time.time() - t0, 1), flush=True)
    rec['capture_file_reads'] = dict(READS)
    rec['seconds'] = round(time.time() - t0, 1)
    jdump(rec, RESULTS / 'broadcast_prep.json')


if __name__ == '__main__':
    main()
