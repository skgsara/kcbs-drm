"""Eligibility census: how much of the received broadcast could the handoff's HQ/GSC pipeline reach?

Reads only clear fields (mode bytes, counters, CRCs) of every complete group in every local archive,
plus, for the Nov 25-26 contrib dumps, the text-derived ks[0..15] (used only to read the HQ class bit of
role-0/1 0xF8 frames). The March dumps (benchmark transfer split) are read for mode bytes and counters
only; no keys, text or masked payload byte of them is read.

    python census.py            # writes census.json, groups.csv, gsc_hq_K5_groups.csv next to this file
"""
import collections, json, os, sys
from datetime import datetime, timedelta, timezone
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sources as S

ROOT = S.ROOT
KS = (3, 5, 8)
MODE_POS = [(2 + c) if r == 0 else ((39 if r == 1 else 72 if r == 2 else 105) + 131 * c)
            for c in range(5) for r in range(4)]
PAYLOAD0_POS = [(7 if r == 0 else 40 if r == 1 else 73 if r == 2 else 106) + 131 * c
                for c in range(5) for r in range(4)]
KEYFILES = {  # contrib key archives (Nov 25-26); crc_supported all True = full ks[0..15]
    'contrib/kcbsdrm/keys/keys_2026-11-25.npz',
    'contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz',
    'contrib/kcbsdrm/keys/keys_2026-11-25_2242KST_3205_hl5ntr.npz',
    'contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz',
    'contrib/kcbsdrm/keys/keys_2026-11-26_0642KST_merged.npz',
    'contrib/kcbsdrm/keys/keys_2026-11-26_1008KST_merged.npz',
}
TARGET = 43752489
CLAIM = ['a57be4e7cfc711792be278', 'd2cc70cb100a0177d22ae3', 'dd7fc41616eebf879a6143', '9a096b98e7a30dba0dc000']
# counter clock: anchored on the Nov 26 05:00 KST dump's first complete group; residuals at 9 dated
# anchors (Mar 16 .. Nov 27) are -311 .. +26 s.
EPOCH = datetime(2026, 11, 26, 5, 0, tzinfo=timezone(timedelta(hours=9))) - timedelta(seconds=1.2 * 43752039)


def est_utc(c):
    return (EPOCH + timedelta(seconds=1.2 * int(c))).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M')


# ------------------------------------------------------------------ mode-byte families
def family(m):
    """Fine family of a 13.2 kbps SWB mode byte (5-bit signalling index = m >> 3; see README)."""
    idx = m >> 3
    if idx == 31:
        if m & 4:
            return 'TCX20'                      # HQ/TCX switching bit = 1
        return {0xF8: 'HQ_F8', 0xF9: 'HQ_F9', 0xFA: 'HQ_FA', 0xFB: 'HQ_FB'}[m]
    if idx == 14:
        return 'GSC_INA_BWE' if m & 4 else 'GSC_INA_TBE'
    if idx == 13:
        return 'GSC_AUD'
    if idx in (10, 11, 12, 19, 20):
        return 'ACELP_SWB'
    if idx < 29:
        return 'ACELP_other'                    # NB/WB ACELP or channel-aware indices
    return 'LRMDCT_NB_WB'


FAMILIES = ['HQ_F8', 'HQ_F9', 'HQ_FA', 'HQ_FB', 'TCX20', 'GSC_INA_BWE', 'GSC_INA_TBE', 'GSC_AUD',
            'ACELP_SWB', 'ACELP_other', 'LRMDCT_NB_WB']
FAM_OF = np.array([FAMILIES.index(family(m)) for m in range(256)])
A1_FAMILY = np.array([2 if (m >> 3) >= 29 and not m & 4 else 1 if (m >> 3) >= 29 else 0 for m in range(256)])  # 0 ACELP 1 TCX20 2 HQ


def modes_of(g):
    """(15 cycles, 4 roles) clear mode bytes of a 2148-byte group (frame f = 20*phase + 4*cycle + role)."""
    a = np.frombuffer(g, np.uint8).reshape(3, 716)
    return np.array([[a[p, MODE_POS[4 * c + r]] for r in range(4)] for p in range(3) for c in range(5)], np.uint8)


def payload0_of(g):
    a = np.frombuffer(g, np.uint8).reshape(3, 716)
    return np.array([[a[p, PAYLOAD0_POS[4 * c + r]] for r in range(4)] for p in range(3) for c in range(5)], np.uint8)


def longest_run(mask):
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


# ------------------------------------------------------------------ load and pool
def pool():
    files, copies = [], collections.defaultdict(list)
    for cat, rel in S.find_sources():
        g, meta = S.load(cat, rel)
        cs = sorted(g)
        files.append(dict(path=rel, category=cat, sha256=S.sha256(os.path.join(ROOT, rel)),
                          complete_groups=len(cs), counter_first=cs[0] if cs else None,
                          counter_last=cs[-1] if cs else None,
                          est_utc_first=est_utc(cs[0]) if cs else None, est_utc_last=est_utc(cs[-1]) if cs else None,
                          meta={k: v for k, v in meta.items() if k != 'other_sizes'}))
        for c, lst in g.items():
            for b in lst:
                copies[c].append((rel, cat, b))
    groups, origin, disagree = {}, {}, []
    for c, lst in copies.items():
        u = {b for _, _, b in lst}
        if len(u) > 1:
            disagree.append(c)
        groups[c] = lst[0][2]
        origin[c] = dict(files=sorted({r for r, _, _ in lst}), categories=sorted({k for _, k, _ in lst}))
    return files, groups, origin, disagree


def sessions_of(counters, gap=750):
    """Split sorted counters into recording sessions at gaps > `gap` groups (15 min)."""
    cs = sorted(counters)
    out, cur = [], [cs[0]]
    for c in cs[1:]:
        if c - cur[-1] > gap:
            out.append(cur)
            cur = []
        cur.append(c)
    out.append(cur)
    return out


def load_keys():
    ks = {}
    for f in sorted(KEYFILES):
        z = np.load(os.path.join(ROOT, f))
        for c, k, s in zip(z['counters'], z['ks'], z['crc_supported']):
            c = int(c)
            full = bool(s.all())
            if c in ks and ks[c][1] and full and not np.array_equal(ks[c][0], k):
                raise ValueError('conflicting full keys for %d' % c)
            if c not in ks or (full and not ks[c][1]):
                ks[c] = (k.copy(), full)
    return ks


# ------------------------------------------------------------------ per-group features
def features(g, ks16=None):
    m = modes_of(g)                     # (15, 4)
    fam = FAM_OF[m]
    F8 = fam == FAMILIES.index('HQ_F8')
    gsc_ina = (m >= 0x74) & (m <= 0x77)
    gsc_any = np.isin(fam, [FAMILIES.index('GSC_INA_BWE'), FAMILIES.index('GSC_INA_TBE'), FAMILIES.index('GSC_AUD')])
    out = dict(
        nF8=F8.sum(0).tolist(), runF8=[longest_run(F8[:, r]) for r in range(4)],
        nF9=(m == 0xF9).sum(0).tolist(), nFAB=((m == 0xFA) | (m == 0xFB)).sum(0).tolist(),
        nGSC=gsc_ina.sum(0).tolist(), nGSCany=gsc_any.sum(0).tolist(),
        fam_counts=np.bincount(fam.ravel(), minlength=len(FAMILIES)).tolist(),
        a1_counts=np.bincount(A1_FAMILY[m].ravel(), minlength=3).tolist(),
        mode_hist=collections.Counter(m.ravel().tolist()))
    if ks16 is not None:
        p0 = payload0_of(g)
        # HQ SWB 13.2 kbps class: hqswb_clas = (mode & 1) << 1 | payload0 >> 7; for 0xF8, transient iff bit set.
        tr = [((p0[:, r] ^ ks16[11 * r]) >> 7).astype(bool) & F8[:, r] for r in (0, 1)]
        out['nF8_transient_r01'] = [int(t.sum()) for t in tr]
        out['nF8_stationary_r01'] = [int((F8[:, r] & ~tr[i]).sum()) for i, r in enumerate((0, 1))]
    return out


def tiers(f, K, gsc_key='nGSC', count_key='nF8', role1_count=None):
    n = list(f[count_key])
    if role1_count is not None:
        n[1] = role1_count
    hq = [n[r] >= K for r in (1, 2, 3)]
    gs = [n[r] >= K and f[gsc_key][r] >= 1 for r in (1, 2, 3)]
    return dict(gsc_hq=all(gs), hq_only=all(hq), partial=any(hq), partial_gsc=any(gs),
                n_roles_hq=sum(hq), n_roles_gsc=sum(gs),
                chain_hq=all(hq) and n[0] >= K, hidden_bytes_hq=sum(b for b, e in zip((6, 11, 10), hq) if e),
                hidden_bytes_gsc=sum(b for b, e in zip((6, 11, 10), gs) if e))


def runs(counters, flag):
    """Run lengths of consecutive eligible groups. strict: any non-eligible or missing counter breaks a run.
    bridged: only a complete non-eligible group breaks a run (missing counters are skipped)."""
    cs = sorted(counters)
    strict, bridged = [], []
    cur_s = cur_b = 0
    prev = None
    for c in cs:
        if prev is not None and c != prev + 1 and cur_s:
            strict.append(cur_s); cur_s = 0
        if flag[c]:
            cur_s += 1; cur_b += 1
        else:
            if cur_s: strict.append(cur_s)
            if cur_b: bridged.append(cur_b)
            cur_s = cur_b = 0
        prev = c
    if cur_s: strict.append(cur_s)
    if cur_b: bridged.append(cur_b)
    return strict, bridged


def clusters(counters, flag, gap):
    """Clusters of eligible counters whose neighbours are <= gap groups apart."""
    e = sorted(c for c in counters if flag[c])
    if not e:
        return []
    out, cur = [], [e[0]]
    for c in e[1:]:
        if c - cur[-1] > gap:
            out.append(cur); cur = []
        cur.append(c)
    out.append(cur)
    return [(x[0], x[-1], len(x)) for x in out]


def dist(v):
    v = np.asarray(v)
    if not len(v):
        return dict(n=0)
    return dict(n=int(len(v)), total=int(v.sum()), median=float(np.median(v)), mean=round(float(v.mean()), 2),
                max=int(v.max()), p90=float(np.percentile(v, 90)),
                hist={'1': int((v == 1).sum()), '2-4': int(((v >= 2) & (v <= 4)).sum()),
                      '5-9': int(((v >= 5) & (v <= 9)).sum()), '10-49': int(((v >= 10) & (v <= 49)).sum()),
                      '>=50': int((v >= 50).sum())})


def pct(a, b):
    return round(100.0 * a / b, 2) if b else None


def main():
    files, groups, origin, disagree = pool()
    keys = load_keys()
    counters = sorted(groups)
    F = {}
    for c in counters:
        k = keys.get(c)
        full = k is not None and k[1]
        F[c] = features(groups[c], k[0] if full else None)
        F[c]['full_ks'] = bool(full)
        F[c]['category'] = 'march' if any(x.startswith('march') for x in origin[c]['categories']) else \
            'nov_dream' if 'nov_dream' in origin[c]['categories'] else 'example'
    # sessions (deduplicated), labelled by contributing files
    sess = []
    for s in sessions_of(counters):
        fl = sorted({f for c in s for f in origin[c]['files']})
        sess.append(dict(first=s[0], last=s[-1], complete_groups=len(s), span_groups=s[-1] - s[0] + 1,
                         est_utc_first=est_utc(s[0]), est_utc_last=est_utc(s[-1]),
                         est_kst_first=(EPOCH + timedelta(seconds=1.2 * s[0])).strftime('%Y-%m-%d %H:%M KST'),
                         category=F[s[0]]['category'], files=fl, counters=s))

    def summarise(cs, span):
        n = len(cs)
        out = dict(complete_groups=n, span_groups=span, complete_seconds=round(1.2 * n, 1),
                   span_seconds=round(1.2 * span, 1), full_ks_groups=sum(F[c]['full_ks'] for c in cs))
        fam = np.sum([F[c]['fam_counts'] for c in cs], 0)
        a1 = np.sum([F[c]['a1_counts'] for c in cs], 0)
        out['frame_family_pct'] = {k: pct(v, fam.sum()) for k, v in zip(FAMILIES, fam)}
        out['a1_family_pct'] = dict(ACELP_incl_GSC=pct(a1[0], a1.sum()), TCX20=pct(a1[1], a1.sum()), HQ=pct(a1[2], a1.sum()))
        out['groups_with_any_F8_in_roles123'] = sum(any(F[c]['nF8'][r] for r in (1, 2, 3)) for c in cs)
        out['groups_with_GSC_INA_in_each_role123'] = sum(all(F[c]['nGSC'][r] for r in (1, 2, 3)) for c in cs)
        for K in KS:
            t = [tiers(F[c], K) for c in cs]
            tg = [tiers(F[c], K, gsc_key='nGSCany') for c in cs]
            tr = [tiers(F[c], K, count_key='runF8') for c in cs]
            d = {}
            for name in ('gsc_hq', 'hq_only', 'partial', 'partial_gsc', 'chain_hq'):
                cnt = sum(x[name] for x in t)
                d[name] = dict(groups=cnt, pct_complete=pct(cnt, n), pct_span=pct(cnt, span))
            d['gsc_hq_anyGSC'] = dict(groups=sum(x['gsc_hq'] for x in tg), pct_complete=pct(sum(x['gsc_hq'] for x in tg), n))
            d['hq_only_run'] = dict(groups=sum(x['hq_only'] for x in tr), pct_complete=pct(sum(x['hq_only'] for x in tr), n))
            d['roles_eligible_hist_hq'] = np.bincount([x['n_roles_hq'] for x in t], minlength=4).tolist()
            d['roles_eligible_hist_gsc'] = np.bincount([x['n_roles_gsc'] for x in t], minlength=4).tolist()
            d['hidden_bytes_reachable_pct_hq'] = pct(sum(x['hidden_bytes_hq'] for x in t), 27 * n)
            d['hidden_bytes_reachable_pct_gsc'] = pct(sum(x['hidden_bytes_gsc'] for x in t), 27 * n)
            kc = [c for c in cs if F[c]['full_ks']]
            tk = [tiers(F[c], K) for c in kc]
            d['full_ks'] = {name: dict(groups=sum(x[name] for x in tk), pct_full_ks=pct(sum(x[name] for x in tk), len(kc)))
                            for name in ('gsc_hq', 'hq_only', 'partial', 'chain_hq')}
            # role-1 stationary (non-transient) count from the text-revealed ks[11]; roles 2-3 stay upper bounds
            ts = [tiers(F[c], K, role1_count=F[c]['nF8_stationary_r01'][1]) for c in kc]
            d['full_ks']['gsc_hq_role1_stationary'] = dict(groups=sum(x['gsc_hq'] for x in ts),
                                                           pct_full_ks=pct(sum(x['gsc_hq'] for x in ts), len(kc)))
            d['full_ks']['hq_only_role1_stationary'] = dict(groups=sum(x['hq_only'] for x in ts),
                                                            pct_full_ks=pct(sum(x['hq_only'] for x in ts), len(kc)))
            # next group complete with full ks (handoff's cross-group R3[cyc14] -> next R0[cyc0] check)
            nxt = [c for c, x in zip(cs, t) if x['gsc_hq'] and (c + 1) in F and F[c + 1]['full_ks']]
            d['gsc_hq_with_next_group_keyed'] = len(nxt)
            out['K%d' % K] = d
        return out

    pooled = summarise(counters, sum(s['span_groups'] for s in sess))
    per_session = []
    for s in sess:
        x = summarise(s['counters'], s['span_groups'])
        x.update({k: v for k, v in s.items() if k != 'counters'})
        per_session.append(x)
    by_cat = {}
    for cat in ('nov_dream', 'example', 'march'):
        ss = [s for s in sess if s['category'] == cat]
        cs = [c for s in ss for c in s['counters']]
        if cs:
            by_cat[cat] = summarise(cs, sum(s['span_groups'] for s in ss))

    # pooled without the 27 groups that only an HQ-selected archive contributes (content-selected, not a window)
    sel = [c for c in counters if origin[c]['files'] == ['examples/nov28/hq-neighbors/eligible-data-units.npz']]
    rest = [c for c in counters if c not in set(sel)]
    by_cat['all_excl_hq_selected'] = summarise(rest, sum(s['span_groups'] for s in sess) - len(sel))
    by_cat['all_excl_hq_selected']['excluded_counters'] = sel

    # transient share among role-0/1 0xF8 frames (keyed groups)
    kc = [c for c in counters if F[c]['full_ks']]
    tr = np.sum([F[c]['nF8_transient_r01'] for c in kc], 0)
    st = np.sum([F[c]['nF8_stationary_r01'] for c in kc], 0)
    transient = dict(role0=dict(F8=int(tr[0] + st[0]), transient=int(tr[0]), pct=pct(tr[0], tr[0] + st[0])),
                     role1=dict(F8=int(tr[1] + st[1]), transient=int(tr[1]), pct=pct(tr[1], tr[1] + st[1])))

    # mode-byte histogram, pooled
    mh = collections.Counter()
    for c in counters:
        mh.update(F[c]['mode_hist'])
    tot = sum(mh.values())
    mode_hist = [dict(mode='%02X' % m, frames=v, pct=pct(v, tot), family=family(m)) for m, v in mh.most_common()]

    # time clustering of eligible groups (pooled over sessions; runs never cross sessions)
    clustering = {}
    for K in KS:
        for name in ('gsc_hq', 'hq_only', 'partial'):
            flag = {c: tiers(F[c], K)[name] for c in counters}
            st_all, br_all, cl30, cl120 = [], [], [], []
            for s in sess:
                a, b = runs(s['counters'], flag)
                st_all += a; br_all += b
                cl30 += clusters(s['counters'], flag, 25)
                cl120 += clusters(s['counters'], flag, 100)
            clustering['K%d_%s' % (K, name)] = dict(
                eligible=sum(flag.values()), strict_runs=dist(st_all), bridged_runs=dist(br_all),
                clusters_gap30s=dict(n=len(cl30), sizes=dist([x[2] for x in cl30])),
                clusters_gap120s=dict(n=len(cl120), sizes=dist([x[2] for x in cl120]),
                                      list=[dict(first=a, last=b, eligible=n, est_utc=est_utc(a)) for a, b, n in cl120]))

    # programme segments: HQ-only clusters (gap <= 120 s) and whether each holds a GSC+HQ group
    segments = {}
    for K in KS:
        hq = {c: tiers(F[c], K)['hq_only'] for c in counters}
        gs = {c: tiers(F[c], K)['gsc_hq'] for c in counters}
        segs = []
        for s in sess:
            for a, b, n in clusters(s['counters'], hq, 100):
                inside = [c for c in s['counters'] if a <= c <= b]
                g_in = [c for c in inside if gs[c]]
                segs.append(dict(first=a, last=b, est_utc=est_utc(a), span_s=round(1.2 * (b - a + 1), 1),
                                 complete=len(inside), hq_only=n, gsc_hq=len(g_in),
                                 gsc_hq_keyed=sum(F[c]['full_ks'] for c in g_in),
                                 hq_only_keyed=sum(F[c]['full_ks'] for c in inside if hq[c]),
                                 gsc_hq_counters=g_in))
        segments['K%d' % K] = dict(n=len(segs), with_gsc_hq=sum(x['gsc_hq'] > 0 for x in segs),
                                   with_gsc_hq_keyed=sum(x['gsc_hq_keyed'] > 0 for x in segs),
                                   with_hq_only_keyed=sum(x['hq_only_keyed'] > 0 for x in segs),
                                   span_s=dist([int(round(x['span_s'])) for x in segs]), list=segs)

    # min over roles 1..3 of F8 count: distribution (all groups)
    minF8 = np.bincount([min(F[c]['nF8'][1:]) for c in counters], minlength=16).tolist()

    # positive control: the handoff's group
    tg = None
    if TARGET in groups:
        m = modes_of(groups[TARGET])
        claim = np.array([list(bytes.fromhex(x)) for x in CLAIM], np.uint8)
        p0 = payload0_of(groups[TARGET])
        F8 = m == 0xF8
        trans = {r: [int(cy) for cy in np.flatnonzero(F8[:, r] & (((p0[:, r] ^ claim[r, 0]) >> 7) == 1))] for r in range(4)}
        tg = dict(counter=TARGET, features={k: v for k, v in F[TARGET].items() if k != 'mode_hist'},
                  tiers={K: tiers(F[TARGET], K) for K in KS + (9, 10)},
                  modes=[' '.join('%02x' % x for x in row) for row in m],
                  transient_F8_cycles_under_claimed_key=trans)

    res = dict(files=files, disagreeing_counters=disagree, unique_complete_groups=len(counters),
               sessions=per_session, by_category=by_cat, pooled=pooled, mode_hist=mode_hist,
               transient_F8_role01_full_ks=transient, minF8_roles123_hist=minF8, clustering=clustering,
               segments=segments,
               target=tg, epoch_utc=EPOCH.astimezone(timezone.utc).isoformat())
    with open(os.path.join(HERE, 'census.json'), 'w') as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    # per-group table for downstream selection (counter, est time, per-role counts, flags)
    rows = ['counter,est_utc,full_ks,category,' + ','.join('nF8_r%d' % r for r in range(4)) + ',' +
            ','.join('runF8_r%d' % r for r in range(4)) + ',' + ','.join('nGSC_r%d' % r for r in range(4)) + ',' +
            ','.join('nGSCany_r%d' % r for r in range(4)) + ',nF8_stat_r1,gsc_hq_K5,hq_only_K5,partial_K5']
    for c in counters:
        f = F[c]
        t = tiers(f, 5)
        rows.append('%d,%s,%d,%s,%s,%s,%s,%s,%s,%d,%d,%d' % (
            c, est_utc(c), f['full_ks'], f['category'], ','.join(map(str, f['nF8'])), ','.join(map(str, f['runF8'])),
            ','.join(map(str, f['nGSC'])), ','.join(map(str, f['nGSCany'])),
            f['nF8_stationary_r01'][1] if f['full_ks'] else '', t['gsc_hq'], t['hq_only'], t['partial']))
    with open(os.path.join(HERE, 'groups.csv'), 'w') as fh:
        fh.write('\n'.join(rows) + '\n')
    # the K=5 GSC+HQ groups with their benchmark split (dev/test captures per build_mask_benchmark.CAPTURES)
    split = {'sf_2026-11-25_0448KST_3205_hik.bin': 'dev', 'sf_2026-11-25_0457KST_3205_hik.bin': 'dev',
             'sf_2026-11-25_1246KST_6140_merged.bin': 'dev', 'sf_2026-11-25_2242KST_3205_hl5ntr.bin': 'test',
             'sf_2026-11-26_0500KST_3205_hl5ntr.bin': 'test', 'sf_2026-11-26_0642KST_merged.bin': 'test',
             'sf_2026-11-26_1008KST_merged.bin': 'test'}
    lines = ['counter,est_utc,benchmark_split,full_ks,next_group_full_ks,nF8_r123,nGSC_r123,files']
    for c in counters:
        f = F[c]
        if not tiers(f, 5)['gsc_hq']:
            continue
        fl = [x.split('/')[-1] for x in origin[c]['files']]
        sp = sorted({split.get(x, 'transfer' if f['category'] == 'march' else 'example') for x in fl})
        nxt = str(int(F[c + 1]['full_ks'])) if (c + 1) in F else 'absent'
        lines.append('%d,%s,%s,%d,%s,%s,%s,%s' % (c, est_utc(c), '/'.join(sp), f['full_ks'], nxt,
                                                  ' '.join(map(str, f['nF8'][1:])), ' '.join(map(str, f['nGSC'][1:])),
                                                  ';'.join(fl)))
    with open(os.path.join(HERE, 'gsc_hq_K5_groups.csv'), 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
    return res


if __name__ == '__main__':
    r = main()
    print('unique complete groups', r['unique_complete_groups'], 'disagreeing', len(r['disagreeing_counters']))
    p = r['pooled']
    print('A1 families', p['a1_family_pct'])
    print('fine families', p['frame_family_pct'])
    for K in KS:
        d = p['K%d' % K]
        print('K=%d' % K, {k: d[k] for k in ('gsc_hq', 'hq_only', 'partial', 'chain_hq', 'gsc_hq_anyGSC', 'hq_only_run')})
        print('    full_ks', d['full_ks'], 'next keyed', d['gsc_hq_with_next_group_keyed'])
    print('transient', r['transient_F8_role01_full_ks'])
    print('target', r['target']['tiers'][5], r['target']['transient_F8_cycles_under_claimed_key'])
