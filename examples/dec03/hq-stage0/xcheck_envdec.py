#!/usr/bin/env python3
"""Independent cross-check of the HQ field-trace envelope pointer (fieldmap.py / EVS_dec_hqtrace) with the
separately validated exact HQ_NORMAL envelope decoder envdec.c (examples/nov30/handoff-review/role0-labelled).

    gcc -O2 -std=gnu99 -fPIC -shared -o work/hq-stage0/xcheck/libenvdec.so \
        examples/nov30/handoff-review/role0-labelled/envdec.c
    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec03/hq-stage0/xcheck_envdec.py

Inputs (development data only): work/devsets/dev0448.npz and dev1246.npz (accepted groups), the trace table
work/hq-stage0/fieldmap-frames.csv.gz, its summary examples/dec03/hq-stage0/fieldmap-dev.json, the G.192 streams
in work/hq-stage0/streams/*.192 (only to check that the traced decoder was fed the same words), and the earlier
archive-wide envdec figures in examples/nov30/handoff-review/role0-labelled/results/validate_envdec.json.

Words are rebuilt here from the npz files with scripts/keyed_listen.words(): role 0 has payload octets
j0..j10 (KEYED = 0,3,...,30) unmasked with ks[0..10]; role 1 only j0..j4 with ks[11..15] (j5..j10 stay
ciphertext).

Bit numbering: envdec.c and the trace both count word bits from the first bit of the 33-octet word
(mode octet = bits 0..7, payload bit p = word bit p + 8). envdec.c starts reading the 2-bit class at bit 7,
so its env_start is 9, the same as the trace's st->next_bit_pos after the class: the offset is 0 for 0xF8.
0xFA (core-switch) words carry the class at bits 8..9 and the envelope from bit 10 (trace claim). envdec.c
does not know this layout; as an extra check these words are shifted left by one bit (word bit b -> b-1,
last bit padded with 0) before envdec, and 1 is added to envdec's positions. This 0xFA path is outside
envdec.c's validated domain and is reported separately.

Output: examples/dec03/hq-stage0/xcheck-envdec.json.
"""
import sys
sys.dont_write_bytecode = True

import collections  # noqa: E402
import csv  # noqa: E402
import ctypes  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED  # noqa: E402
from keyed_listen import words  # noqa: E402

CAPTURES = ('dev0448', 'dev1246')
ENVDEC_C = ROOT/'examples/nov30/handoff-review/role0-labelled/envdec.c'
LIB = ROOT/'work/hq-stage0/xcheck/libenvdec.so'
TRACE_CSV = ROOT/'work/hq-stage0/fieldmap-frames.csv.gz'
TRACE_JSON = ROOT/'examples/dec03/hq-stage0/fieldmap-dev.json'
STREAMS = ROOT/'work/hq-stage0/streams'
ARCHIVE = ROOT/'examples/nov30/handoff-review/role0-labelled/results/validate_envdec.json'
OUT = ROOT/'examples/dec03/hq-stage0/xcheck-envdec.json'
HQ_MODES = (0xF8, 0xF9, 0xFA, 0xFB)
QS = [0, 1, 5, 50, 95, 99, 100]
LIMITS = (104, 112, 128)
BANDS = 22
L_QINT = 322122547   # rom_com.c:14222, as in role0-labelled/common.py
BQ0 = 40             # calibrated in validate_envdec.json (bq0)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ envdec.c through ctypes
_lib = ctypes.CDLL(str(LIB))
_lib.envdec_batch.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                              ctypes.c_void_p, ctypes.c_void_p]
_lib.envdec_batch.restype = None


def envdec(frames):
    fr = np.ascontiguousarray(np.asarray(frames, np.uint8).reshape(-1, 33))
    n = len(fr)
    meta = np.zeros((n, 8), np.int32)
    bq2 = np.zeros((n, BANDS), np.int32)
    dep = np.zeros((n, BANDS), np.int32)
    h = np.zeros((n, BANDS), np.int32)
    if n:
        _lib.envdec_batch(fr.ctypes.data, n, meta.ctypes.data, bq2.ctypes.data, dep.ctypes.data, h.ctypes.data)
    return dict(status=meta[:, 0], ber=meta[:, 1], env_start=meta[:, 2], env_end=meta[:, 3], cmode=meta[:, 4],
                msb_end=meta[:, 5], clas=meta[:, 6], lcmode=meta[:, 7], bq2=bq2, dep=dep, h=h)


def l_mls(lv, v):
    v = np.asarray(v, np.int64)
    lo = lv & 0xFFFF
    hi = (lv >> 16) & 0xFFFF
    if hi >= 0x8000:
        hi -= 0x10000
    return ((lo*v) >> 15) + 2*v*hi


def energies(bq2):
    bq1 = np.cumsum(bq2, axis=-1) + BQ0
    return (l_mls(L_QINT, bq1).astype(np.float64)/16384.0).astype(np.float32).astype(np.float64)


def shift_left_1(fr):
    """Word bit b -> b-1 for b >= 1 (bit 0 dropped, last bit 0)."""
    bits = np.unpackbits(fr, axis=1)
    out = np.zeros_like(bits)
    out[:, :-1] = bits[:, 1:]
    return np.packbits(out, axis=1)


# ------------------------------------------------------------------ words from the DEV npz files
def rebuild(cap):
    z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
    counters, du, ks, acc = z['counters'].astype(np.int64), z['du'], z['ks'], z['accepted']
    assert (np.diff(counters) > 0).all()
    first = int(counters[0])
    recs = []
    for i in np.flatnonzero(acc):
        modes, payload = words(du[i])
        w = np.concatenate([modes[:, None], payload], 1).astype(np.uint8)
        w[0::4, 1 + KEYED] ^= ks[i][:11]
        w[1::4, 1 + KEYED[:5]] ^= ks[i][11:16]
        base = (int(counters[i]) - first)*60
        for s in range(60):
            if s % 4 in (0, 1):
                recs.append((base + s, int(counters[i]), s, s % 4, w[s]))
    return dict(first=first, last=int(counters[-1]), n_groups=len(counters), n_accepted=int(acc.sum()), recs=recs)


def read_g192(path):
    """List of (good, 33-octet word or None) per slot."""
    a = np.fromfile(path, '<u2')
    out = []
    i = 0
    while i < len(a):
        sync, n = int(a[i]), int(a[i + 1])
        i += 2
        if sync == 0x6B21 and n == 264:
            out.append((True, np.packbits(a[i:i + 264] == 0x81)))
            i += 264
        else:
            assert sync == 0x6B20 and n == 0, (path, i, sync, n)
            out.append((False, None))
    return out


# ------------------------------------------------------------------ trace table
def load_trace():
    rows = {}
    with gzip.open(TRACE_CSV, 'rt', newline='') as fh:
        for r in csv.DictReader(fh):
            d = {}
            for k, v in r.items():
                if k in ('capture', 'stream', 'prev_family'):
                    d[k] = v
                elif v == '':
                    d[k] = None
                elif any(c in v for c in '.e') and not v.lstrip('-').isdigit():
                    d[k] = float(v)
                else:
                    d[k] = int(v)
            key = (d['capture'], d['stream'], d['frame'])
            assert key not in rows
            rows[key] = d
    return rows


def quant(v):
    v = np.asarray(v, float)
    if not len(v):
        return dict(n=0)
    d = dict(n=int(len(v)), quantiles_pct=QS, quantiles=[float(x) for x in np.percentile(v, QS)])
    for lim in LIMITS:
        d[f'gt_{lim}'] = int((v > lim).sum())
        d[f'share_gt_{lim}'] = round(float((v > lim).mean()), 4)
    d['max'] = int(v.max())
    return d


def two_prop(k1, n1, k2, n2):
    p1, p2 = k1/n1, k2/n2
    p = (k1 + k2)/(n1 + n2)
    se = math.sqrt(p*(1 - p)*(1/n1 + 1/n2))
    return dict(p_dev=round(p1, 4), p_archive=round(p2, 4), z=round((p1 - p2)/se, 2) if se else None)


def main():
    out = dict(
        purpose='independent cross-check of fieldmap-frames.csv.gz env_end (traced reference decoder) with envdec.c',
        bit_numbering=('both tools: word bits from the first bit of the 33-octet word (mode octet bits 0..7, payload '
                       'bit p = word bit p+8). envdec reads the class at bits 7..8, env_start 9 = trace env_start 9 '
                       'for 0xF8: offset 0. 0xFA words: shifted left 1 bit before envdec, +1 added back (unvalidated '
                       'extension of envdec, class at 8..9, envelope from 10)'),
        inputs=dict(envdec_c_sha256=sha256(ENVDEC_C), libenvdec_sha256=sha256(LIB),
                    trace_csv_sha256=sha256(TRACE_CSV), trace_json_sha256=sha256(TRACE_JSON),
                    devsets={c: sha256(ROOT/'work/devsets'/f'{c}.npz') for c in CAPTURES},
                    bq0=BQ0, l_qint=L_QINT),
    )
    trace = load_trace()
    tj = json.loads(TRACE_JSON.read_text())

    # ---------------- 1. rebuild words; check against the G.192 streams the traced decoder read
    W = {}
    stream_check = {}
    for cap in CAPTURES:
        rb = rebuild(cap)
        W[cap] = rb
        n_slots = (rb['last'] - rb['first'] + 1)*60
        mine = {(f, ro): w for f, c, s, ro, w in rb['recs']}
        for name, roles in (('A', (0,)), ('B', (0, 1))):
            st = STREAMS/f'{cap}_{name}.192'
            g = read_g192(st)
            good_expected = {f for (f, ro) in mine if ro in roles}
            n_good = sum(1 for x in g if x[0])
            mism = [f for f in good_expected if not (g[f][0] and np.array_equal(g[f][1], mine[(f, f % 60 % 4)]))]
            extra_good = sum(1 for f, x in enumerate(g) if x[0] and f not in good_expected)
            stream_check[f'{cap}_{name}'] = dict(
                stream_sha256=sha256(st),
                stream_sha256_matches_trace_json=sha256(st) == tj['pcm_check'][f'{cap}_{name}']['stream_sha256'],
                slots=len(g), slots_expected=n_slots, good=n_good, good_expected=len(good_expected),
                good_words_differing_from_rebuild=len(mism), unexpected_good_slots=extra_good)
    out['stream_input_check'] = stream_check

    # ---------------- 2. per-frame comparison
    cmp = {}
    disagreements = []
    envs = collections.defaultdict(list)       # (cap, role) -> env_end list of 0xF8 NORMAL (envdec)
    envs_fa = collections.defaultdict(list)
    for cap in CAPTURES:
        recs = W[cap]['recs']
        for stream, role in (('A', 0), ('B', 0), ('B', 1)):
            sel = [r for r in recs if r[3] == role and r[4][0] in HQ_MODES]
            tkeys = {k for k, v in trace.items() if k[0] == cap and k[1] == stream and v['role'] == role}
            mkeys = {(cap, stream, r[0]) for r in sel}
            c = dict(hq_mode_words_rebuilt=len(sel), trace_rows=len(tkeys),
                     rows_only_in_trace=len(tkeys - mkeys), rows_only_in_rebuild=len(mkeys - tkeys))
            c['counter_slot_mode_mismatch'] = sum(
                1 for r in sel if (cap, stream, r[0]) in trace and
                (trace[(cap, stream, r[0])]['counter'], trace[(cap, stream, r[0])]['slot'],
                 trace[(cap, stream, r[0])]['mode']) != (r[1], r[2], int(r[4][0])))
            fr = np.array([r[4] for r in sel], np.uint8).reshape(-1, 33)
            modes = fr[:, 0]
            # class: 0xF8/0xF9 at word bits 7..8, 0xFA/0xFB at 8..9
            bits = np.unpackbits(fr, axis=1)
            clas = np.where(modes >= 0xFA, 2*bits[:, 8] + bits[:, 9], 2*bits[:, 7] + bits[:, 8])
            tclas = np.array([trace.get((cap, stream, r[0]), {}).get('clas', -9) for r in sel])
            c['class_agree'] = int((clas == tclas).sum())
            c['class_disagree'] = int((clas != tclas).sum())
            c['by_mode_class_rebuilt'] = {f'{hex(m)},{k}': int(v) for (m, k), v in sorted(
                collections.Counter(zip(modes.tolist(), clas.tolist())).items())}
            for label, msk, shift in (('F8_NORMAL', (modes == 0xF8) & (clas == 0), 0),
                                      ('FA_NORMAL_shifted', (modes == 0xFA) & (clas == 0), 1)):
                idx = np.flatnonzero(msk)
                sub = fr[idx]
                d = envdec(shift_left_1(sub) if shift else sub)
                E = energies(d['bq2'])
                res = dict(frames=int(len(idx)), envdec_status0=int((d['status'] == 0).sum()),
                           envdec_overrun=int(d['ber'].sum()))
                keys = ('env_start', 'env_end', 'cmode', 'lsb_start', 'be_min', 'be_max', 'be_fail')
                agree = collections.Counter()
                compared = 0
                for t, i in enumerate(idx):
                    k = (cap, stream, sel[i][0])
                    if k not in trace:
                        continue
                    tr = trace[k]
                    compared += 1
                    mine = dict(env_start=int(d['env_start'][t]) + shift, env_end=int(d['env_end'][t]) + shift,
                                cmode=int(d['cmode'][t]),
                                lsb_start=(int(d['msb_end'][t]) + shift) if d['cmode'][t] == 1 else None,
                                be_min=round(float(E[t].min()), 5), be_max=round(float(E[t].max()), 5),
                                be_fail=int(bool(((E[t] > np.float32(45.0)) | (E[t] < np.float32(-6.7))).any())))
                    theirs = dict(env_start=tr['env_start'], env_end=tr['env_end'], cmode=tr['cmode'],
                                  lsb_start=tr['lsb_start'] if tr['cmode'] == 1 else None,
                                  be_min=tr['be_min'], be_max=tr['be_max'], be_fail=tr['be_fail'])
                    ok_all = True
                    for f in keys:
                        if f in ('be_min', 'be_max'):
                            # the trace prints %.5f: it must be a correct 5-decimal rounding of envdec's float
                            exact = float(E[t].min() if f == 'be_min' else E[t].max())
                            ok = theirs[f] is not None and abs(exact - theirs[f]) <= 5.0001e-6
                        else:
                            ok = mine[f] == theirs[f]
                        agree[f] += int(ok)
                        ok_all &= ok
                    agree['all_fields'] += int(ok_all)
                    if not ok_all and len(disagreements) < 25:
                        disagreements.append(dict(capture=cap, stream=stream, role=role, frame=k[2],
                                                  counter=sel[i][1], slot=sel[i][2], kind=label,
                                                  envdec=mine, trace=theirs))
                    if stream != 'B' or role == 1:
                        (envs if not shift else envs_fa)[(cap, role)].append(mine['env_end'])
                res['compared_with_trace_row'] = compared
                res['exact_agreement'] = {f: int(agree[f]) for f in keys + ('all_fields',)}
                res['disagreements_env_end'] = compared - int(agree['env_end'])
                # horizon: envelope a function of bits < env_end; for role 1 all of them must be < 128
                res['envdec_env_end_le128'] = int((d['env_end'] + shift <= 128).sum())
                res['envdec_max_horizon'] = int(d['h'][:, -1].max() + shift) if len(idx) else None
                c[label] = res
            cmp[f'{cap}_{stream}_role{role}'] = c
    out['per_frame_comparison'] = cmp
    tot = collections.Counter()
    for k, c in cmp.items():
        for label in ('F8_NORMAL', 'FA_NORMAL_shifted'):
            tot[label + '_compared'] += c[label]['compared_with_trace_row']
            tot[label + '_env_end_exact'] += c[label]['exact_agreement']['env_end']
            tot[label + '_all_fields_exact'] += c[label]['exact_agreement']['all_fields']
    out['totals'] = dict(tot)
    out['disagreement_examples'] = disagreements

    # ---------------- 2b. negative controls: the comparator must see disagreement when it should
    neg = {}
    mis = agree_mis = 0
    j4_total = j4_agree = j4_gt104 = j4_gt104_agree = j4_env_agree = j4_gt104_env_agree = 0
    for cap in CAPTURES:
        sel = [r for r in W[cap]['recs'] if r[3] in (0, 1) and r[4][0] == 0xF8]
        fr = np.array([r[4] for r in sel], np.uint8).reshape(-1, 33)
        nor = (fr[:, 1] & 0x80) == 0
        d = envdec(fr)
        for t, r in enumerate(sel):
            if not nor[t]:
                continue
            stream = 'A' if r[3] == 0 else 'B'
            # (i) misaligned by one cycle: trace row of the same role 4 slots later
            k2 = (cap, stream, r[0] + 4)
            if k2 in trace and trace[k2]['mode'] == 0xF8 and trace[k2]['clas'] == 0:
                mis += 1
                agree_mis += int(trace[k2]['env_end'] == d['env_end'][t])
        # (ii) role-1 words with j4 (word bits 104..111) left masked
        r1 = [(t, r) for t, r in enumerate(sel) if r[3] == 1 and nor[t]]
        f1 = np.array([sel[t][4] for t, _ in r1], np.uint8).reshape(-1, 33)
        z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
        kidx = {int(c): i for i, c in enumerate(z['counters'])}
        for row, (t, r) in enumerate(r1):
            f1[row, 1 + KEYED[4]] ^= z['ks'][kidx[r[1]]][15]      # re-mask j4
        d1 = envdec(f1)
        E1 = energies(d1['bq2'])
        for row, (t, r) in enumerate(r1):
            tr = trace[(cap, 'B', r[0])]
            ok = (d1['env_end'][row] == tr['env_end'] and abs(float(E1[row].min()) - tr['be_min']) <= 5.0001e-6
                  and abs(float(E1[row].max()) - tr['be_max']) <= 5.0001e-6)
            j4_total += 1
            j4_agree += int(ok)
            j4_env_agree += int(d1['env_end'][row] == tr['env_end'])
            if tr['env_end'] > 104:
                j4_gt104 += 1
                j4_gt104_agree += int(ok)
                j4_gt104_env_agree += int(d1['env_end'][row] == tr['env_end'])
    neg['misaligned_by_one_cycle'] = dict(compared=mis, env_end_agree=agree_mis,
                                          share=round(agree_mis/mis, 4) if mis else None)
    neg['role1_j4_left_masked'] = dict(
        compared=j4_total, env_end_agree=j4_env_agree, env_end_and_be_minmax_agree=j4_agree,
        trace_env_end_gt104=j4_gt104, env_end_agree_when_trace_env_end_gt104=j4_gt104_env_agree,
        env_end_and_be_minmax_agree_when_trace_env_end_gt104=j4_gt104_agree,
        env_end_and_be_minmax_agree_when_trace_env_end_le104=j4_agree - j4_gt104_agree,
        note=('envelopes ending at or before bit 104 never read j4 and must still agree; past 104 the band energies '
              'must change. env_end itself is insensitive to j4 on these words: with deng_cmode 1 the last 22 '
              'envelope bits are fixed-length LSBs (env_end = lsb_start + 22, lsb_start <= 105 on DEV), and the '
              'deng_cmode 0 words past 104 use the shift mode (22 Huffman symbols, then 22*shift fixed bits)'))
    out['negative_controls'] = neg

    # ---------------- 3. own quantiles of env_end (envdec), role 0 (stream A words) and role 1
    q = {}
    for role in (0, 1):
        q[f'role{role}_F8_NORMAL'] = dict(pooled=quant(envs[(CAPTURES[0], role)] + envs[(CAPTURES[1], role)]),
                                          **{c: quant(envs[(c, role)]) for c in CAPTURES})
        allv = [x for c in CAPTURES for x in envs[(c, role)] + envs_fa[(c, role)]]
        q[f'role{role}_F8_plus_FA_NORMAL'] = quant(allv)
    pooled01 = [x for c in CAPTURES for r in (0, 1) for x in envs[(c, r)]]
    q['role0_plus_role1_F8_NORMAL'] = quant(pooled01)
    out['envdec_env_end'] = q

    arch = json.loads(ARCHIVE.read_text())
    na = int(arch['real']['n_normal_with_env'])
    p = q['role0_plus_role1_F8_NORMAL']
    out['archive_comparison'] = dict(
        archive=dict(source=str(ARCHIVE.relative_to(ROOT)), population='role 0 (full key) + role 1 (j0..j4) 0xF8 '
                     'class-bit-0 frames of full-keyed Nov 25-26 archive groups', n=na,
                     real_env_end_quantiles_pct=QS, real_env_end_quantiles=arch['real_env_end_quantiles'],
                     real_env_end_gt_104=arch['real_env_end_gt_104'], real_env_end_gt_128=arch['real_env_end_gt_128'],
                     share_gt_104=round(arch['real_env_end_gt_104']/na, 4)),
        dev=dict(population='role 0 (stream A words) + role 1 (j0..j4) 0xF8 NORMAL, dev0448 + dev1246', n=p['n'],
                 quantiles=p['quantiles'], gt_104=p['gt_104'], gt_128=p['gt_128'], share_gt_104=p['share_gt_104']),
        gt_104_two_proportion=two_prop(p['gt_104'], p['n'], arch['real_env_end_gt_104'], na),
        gt_128_expected_at_archive_rate=round(arch['real_env_end_gt_128']/na*p['n'], 2),
        p_zero_gt_128_at_archive_rate=round(math.exp(-arch['real_env_end_gt_128']/na*p['n']), 3))

    # ---------------- 4. recount headline numbers of fieldmap-dev.json directly from the CSV
    T = list(trace.values())
    r0 = [r for r in T if r['stream'] == 'A' and r['role'] == 0 and r['decoded_hq'] == 1]
    r1 = [r for r in T if r['stream'] == 'B' and r['role'] == 1 and r['decoded_hq'] == 1]
    r1_all = [r for r in T if r['stream'] == 'B' and r['role'] == 1]
    P = tj['captures']['pooled']
    # (a) role-1 eligibility (memo rule)
    el = [r for r in r1 if r['csw'] == 0 and r['be_fail'] == 0 and r['flags_end'] is not None and r['flags_end'] <= 128]
    el_ids = {id(r) for r in el}
    reasons = collections.Counter('csw' if r['csw'] == 1 else 'range_fail' if r['be_fail'] == 1 else
                                  'no_flags_end' if r['flags_end'] is None else 'flags_end>128'
                                  for r in r1 if id(r) not in el_ids)
    # (b) role-0 band shortening
    nor = [r for r in r0 if r['clas'] == 0 and r['n_short_read'] is not None]
    sh = [r for r in nor if r['n_short'] >= 1]
    zero_pk = sum(any((r['short_mask'] >> j) & 1 and r[f'pk{j}'] == 0 for j in range(4)) for r in sh)
    nz_pk = sum(any((r['short_mask'] >> j) & 1 and r[f'pk{j}'] != 0 for j in range(4)) for r in sh)
    # (c) role-0 pointer distribution after envelope / after flags, and role-0 A vs B identity
    env0 = np.array([r['env_end'] for r in r0])
    fl0 = np.array([r['flags_end'] for r in r0])
    ab = collections.Counter()
    for r in r0:
        rbB = trace.get((r['capture'], 'B', r['frame']))
        for f in ('clas', 'cmode', 'env_end', 'p2a_end', 'n_short', 'flags_end', 'tcq_start', 'tcq_end', 'fg_end',
                  'ext_end'):
            ab[f] += int(rbB is None or rbB[f] != r[f])
    rec = dict(
        role1_eligibility=dict(
            csv=dict(eligible=len(el), hq_words=len(r1_all), share=round(len(el)/len(r1_all), 4),
                     reasons=dict(reasons)),
            json=dict(eligible=P['role1_streamB']['eligible']['n'], hq_words=P['role1_streamB']['hq_mode_words'],
                      share=P['role1_streamB']['eligible']['share_of_hq_mode'],
                      reasons=P['role1_streamB']['eligible']['ineligible_reasons'])),
        role0_shortening=dict(
            csv=dict(normal=len(nor), set_ge1=len(sh), zero_peak=zero_pk, nonzero_peak=nz_pk,
                     n_set_hist=dict(collections.Counter(r['n_short'] for r in nor)),
                     read_ge1=sum(r['n_short_read'] >= 1 for r in nor),
                     prev_hqswb_clas=dict(collections.Counter(r['prev_hqswb_clas'] for r in sh)),
                     prev_family=dict(collections.Counter(r['prev_family'] for r in sh))),
            json=dict(normal=P['role0_streamA']['shortening']['normal'],
                      set_ge1=P['role0_streamA']['shortening']['set_ge1'],
                      zero_peak=P['role0_streamA']['shortening']['set_ge1_with_set_flag_on_zero_peak'],
                      nonzero_peak=P['role0_streamA']['shortening']['set_ge1_with_set_flag_on_nonzero_peak'],
                      read_ge1=P['role0_streamA']['shortening']['read_ge1'])),
        role0_pointer_all=dict(
            csv=dict(n=len(r0), env_le={lim: round(float((env0 <= lim).mean()), 4) for lim in (104, 112, 128, 136)},
                     env_max=int(env0.max()),
                     flags_le={lim: round(float((fl0 <= lim).mean()), 4) for lim in (104, 112, 128, 136)},
                     flags_max=int(fl0.max())),
            json=dict(n=P['role0_streamA']['all']['n'],
                      env_le={lim: P['role0_streamA']['all']['env_end'][f'share_le{lim}'] for lim in (104, 112, 128, 136)},
                      env_max=P['role0_streamA']['all']['env_end']['max'],
                      flags_le={lim: P['role0_streamA']['all']['flags_end'][f'share_le{lim}']
                                for lim in (104, 112, 128, 136)},
                      flags_max=P['role0_streamA']['all']['flags_end']['max'])),
        role0_A_vs_B_fields_differing_csv=dict(ab))
    for k in ('role1_eligibility', 'role0_shortening', 'role0_pointer_all'):
        a, b = rec[k]['csv'], rec[k]['json']
        rec[k]['match'] = all(json.dumps(a[f], sort_keys=True, default=str) == json.dumps(b[f], sort_keys=True,
                                                                                        default=str)
                              for f in b)
    out['csv_recount'] = rec
    OUT.write_text(json.dumps(out, indent=1, default=int) + '\n')
    print(json.dumps(dict(stream_input_check=stream_check, totals=out['totals'], negative_controls=neg,
                          disagreements=len(disagreements), envdec_env_end=q,
                          archive_comparison=out['archive_comparison'],
                          recount_match={k: rec[k]['match'] for k in ('role1_eligibility', 'role0_shortening',
                                                                      'role0_pointer_all')}), indent=1, default=int))


if __name__ == '__main__':
    main()
