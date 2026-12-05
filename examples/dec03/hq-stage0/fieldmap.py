#!/usr/bin/env python3
"""HQ low-rate field map on real broadcast DEV words (consult memo ee6495f, stage 0 item 2).

    work/venv311/bin/python examples/dec03/hq-stage0/fieldmap.py [--check] [--work work/hq-stage0]

Inputs (development data): work/devsets/dev0448.npz and dev1246.npz, accepted groups only. For each
capture two G.192 streams are written over the full counter range of the capture (missing and
unaccepted groups stay erased, as in scripts/keyed_listen.py's keyed_timeline):
  A  role 0 exact (ks[0..10] unmasked); every other slot erased (bad frame)
  B  role 0 exact; role 1 good with j0..j4 unmasked (ks[11..15]) and j5..j10 left as ciphertext, so word
     bits >= 128 of role-1 words are garbage; roles 2-3 erased
Both are decoded at 32 kHz (EVS_dec -q 32 in.192 out.raw) with the field-trace decoder built by
build_trace.py. With --check the stock decoder work/evs_gcc_independent/EVS_dec decodes the same streams
and the PCM must be byte-identical.

Word bits count from the start of the 33-octet word (payload bit p = word bit p + 8), like EVS
st->next_bit_pos. j4 = word bits 104..111, j5 = 128..135.

Outputs: WORK/fieldmap-frames.csv.gz (one row per good HQ-mode frame of either stream) and
examples/dec03/hq-stage0/fieldmap-dev.json (summary).
"""
import argparse
import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, write_g192  # noqa: E402
from keyed_listen import words  # noqa: E402

CAPTURES = ('dev0448', 'dev1246')
TRACE_DEC = ROOT/'work/hq-stage0/trace/EVS_dec_hqtrace'
STOCK_DEC = ROOT/'work/evs_gcc_independent/EVS_dec'
SUMMARY = ROOT/'examples/dec03/hq-stage0/fieldmap-dev.json'
HQ_MODES = (0xF8, 0xF9, 0xFA, 0xFB)
CLASS = {0: 'NORMAL', 1: 'TRANSIENT', 2: 'HARMONIC', 3: 'HVQ'}
CORE = {0: 'ACELP', 1: 'TCX20', 2: 'TCX10', 3: 'HQ', 4: 'AMRWB'}
LIMITS = (104, 112, 128, 136)
HQ_CORE = 3


def mode_family(m):
    """Core family of a clear mode octet (0x50-0x9f ACELP per keyed_listen.is_acelp; rarer low octets are
    counted as ACELP too; 0xa0-0xf7 'other')."""
    if m < 0:
        return 'missing'
    if 0xF8 <= m <= 0xFB:
        return 'HQ'
    if m >= 0xFC:
        return 'TCX'
    if m < 0xA0:
        return 'ACELP'
    return 'other'


def timelines(path):
    """Streams A and B plus per-slot metadata over the capture's counter range."""
    z = np.load(path)
    counters, du, ks, accepted = z['counters'].astype(np.int64), z['du'], z['ks'], z['accepted']
    first, last = int(counters[0]), int(counters[-1])
    n = (last - first + 1)*60
    fa = np.zeros((n, 33), np.uint8)
    fb = np.zeros((n, 33), np.uint8)
    ka = np.zeros(n, bool)
    kb = np.zeros(n, bool)
    mode = np.full(n, -1, np.int16)          # clear mode octet of every slot of an accepted group
    ctr = np.repeat(np.arange(first, last + 1), 60)
    slot = np.tile(np.arange(60), last - first + 1)
    for i in np.flatnonzero(accepted):
        base = (int(counters[i]) - first)*60
        modes, payload = words(du[i])
        p = np.concatenate([modes[:, None], payload], 1)
        p[0::4, 1 + KEYED] ^= ks[i][:11]
        p[1::4, 1 + KEYED[:5]] ^= ks[i][11:16]
        fa[base:base + 60] = p
        fb[base:base + 60] = p
        ka[base:base + 60:4] = True
        kb[base:base + 60:4] = True
        kb[base + 1:base + 60:4] = True
        mode[base:base + 60] = modes
    return dict(first=first, last=last, n=n, groups=len(counters), accepted=int(accepted.sum()),
                fa=fa, fb=fb, ka=ka, kb=kb, mode=mode, counter=ctr, slot=slot)


def decode(decoder, stream, raw, err=None):
    with open(err, 'wb') if err else open('/dev/null', 'wb') as fh:
        subprocess.run([str(decoder), '-q', '32', str(stream), str(raw)], check=True,
                       stdout=subprocess.DEVNULL, stderr=fh)
    return hashlib.sha256(Path(raw).read_bytes()).hexdigest()


def parse(err, n):
    """Per-frame decoder records from the trace (stderr) file."""
    frm = {}
    ev = collections.defaultdict(dict)
    with open(err, errors='replace') as fh:
        for line in fh:
            if not line.startswith(('HQF,', 'HQC,', 'HQT,')):
                continue
            f = line.rstrip('\n').split(',')
            fr = int(f[1])
            if f[0] == 'HQF':
                frm[fr] = list(map(int, f[2:]))
            else:
                key = f[0][2] + ':' + f[2]   # 'C:entry', 'T:entry', ...
                assert key not in ev[fr], (fr, key)
                ev[fr][key] = [float(x) if '.' in x else int(x) for x in f[3:]]
    assert len(frm) == n and min(frm) == 0 and max(frm) == n - 1, (len(frm), n)
    return frm, ev


COLS = ['capture', 'stream', 'frame', 'counter', 'slot', 'role', 'mode', 'prev_mode', 'prev_family',
        'csw', 'hq_core_type', 'dec_last_core_in', 'dec_last_core', 'prev_bfi', 'prev_hqswb_clas', 'num_bits', 'clas', 'is_transient',
        'cmode', 'env_start', 'lsb_start', 'env_end', 'ebits', 'be_min', 'be_max', 'be_fail', 'p2a_end', 'p2a_mask',
        'n_short_read', 'n_short', 'short_mask', 'spt_end', 'flags_end', 'bit_budget', 'bb_fail', 'ba_fail', 'tcq_start',
        'tcq_budget', 'tcq_end', 'fg_end', 'ext_end', 'ext_bits', 'lr_end', 'ber_flag_sticky', 'pk0', 'pk1', 'pk2', 'pk3']


def rows_for(cap, name, tl, keep, frm, ev):
    out = []
    mode = tl['mode']
    for fr in np.flatnonzero(keep):
        m = int(mode[fr])
        if m not in HQ_MODES:
            continue
        e = ev.get(int(fr), {})
        bfi_in, bfi, core, cmode_, lastc, brate, ber = frm[int(fr)]
        g = lambda k, i=0: (e[k][i] if k in e else '')   # noqa: E731
        pm = int(mode[fr - 1]) if fr > 0 else -1
        r = dict(capture=cap, stream=name, frame=int(fr), counter=int(tl['counter'][fr]), slot=int(tl['slot'][fr]),
                 role=int(tl['slot'][fr]) % 4, mode=m, prev_mode=pm, prev_family=mode_family(pm),
                 csw=g('C:entry', 2), hq_core_type=g('C:entry', 1), dec_last_core_in=lastc, dec_last_core=g('C:entry', 4),
                 prev_bfi=g('C:entry', 5), prev_hqswb_clas=g('T:entry', 2), num_bits=g('C:nbits', 0),
                 clas=g('T:envstart', 1), is_transient=g('T:envstart', 2), cmode=g('T:cmode', 1),
                 env_start=g('T:envstart', 0), lsb_start=g('T:lsbstart', 0), env_end=g('T:envend', 0),
                 ebits=g('T:envend', 1), be_min=g('T:berange', 0), be_max=g('T:berange', 1), be_fail=g('T:berange', 2),
                 p2a_end=g('T:p2aend', 0), p2a_mask=g('T:p2aend', 2), n_short_read=g('T:spt', 1), n_short=g('T:spt', 2),
                 short_mask=g('T:spt', 3), spt_end=g('T:spt', 0), flags_end=g('T:flagsend', 0),
                 bit_budget=g('T:flagsend', 1), bb_fail=int('T:bbfail' in e), ba_fail=int('T:bafail' in e),
                 tcq_start=g('T:tcqstart', 0),
                 tcq_budget=g('T:tcqstart', 1), tcq_end=g('T:tcqend', 0), fg_end=g('T:fgend', 0),
                 ext_end=g('T:bweend', 0), lr_end=g('C:lrdone', 0), ber_flag_sticky=ber,
                 pk0=g('T:envstart', 5), pk1=g('T:envstart', 6), pk2=g('T:envstart', 7), pk3=g('T:envstart', 8))
        r['ext_bits'] = (r['ext_end'] - r['fg_end']) if r['ext_end'] != '' else ''
        r['_decoded_hq'] = (bfi == 0 and core == HQ_CORE and 'T:envstart' in e)
        out.append(r)
    return out


def share(x, d):
    return round(x/d, 4) if d else None


def dist(v):
    v = np.asarray([x for x in v if x != ''], float)
    if not len(v):
        return dict(n=0)
    d = dict(n=int(len(v)))
    for lim in LIMITS:
        d[f'le{lim}'] = int((v <= lim).sum())
        d[f'share_le{lim}'] = share(int((v <= lim).sum()), len(v))
    d['max'] = int(v.max())
    d['p50'] = float(np.median(v))
    d['p99'] = float(np.percentile(v, 99))
    return d


def summarize(rows, role, eligibility=False):
    rs = [r for r in rows if r['role'] == role]
    dec = [r for r in rs if r['_decoded_hq']]
    s = dict(hq_mode_words=len(rs), decoded_as_hq=len(dec))
    s['not_decoded_as_hq'] = [dict(frame=r['frame'], mode=hex(r['mode'])) for r in rs if not r['_decoded_hq']][:20]
    s['by_mode'] = {hex(k): v for k, v in sorted(collections.Counter(r['mode'] for r in rs).items())}
    s['by_mode_clas'] = {f'{hex(k[0])},{CLASS.get(k[1], k[1])}': v for k, v in
                         sorted(collections.Counter((r['mode'], r['clas']) for r in dec).items())}
    fa = [r for r in dec if r['mode'] in (0xFA, 0xFB)]
    s['mode_FA_FB'] = dict(
        n=len(fa), csw_flag=dict(collections.Counter(r['csw'] for r in fa)),
        clas=dict(collections.Counter(CLASS[r['clas']] for r in fa)),
        env_start=dict(collections.Counter(r['env_start'] for r in fa)),
        num_bits=dict(collections.Counter(r['num_bits'] for r in fa)),
        prev_slot_family=dict(collections.Counter(r['prev_family'] for r in fa)),
        dec_last_core=dict(collections.Counter(CORE.get(r['dec_last_core'], r['dec_last_core']) for r in fa)),
        ext_end=dict(collections.Counter(r['ext_end'] for r in fa)),
        cmode1_share=share(sum(r['cmode'] == 1 for r in fa), len(fa)))
    nfa = [r for r in dec if r['mode'] not in (0xFA, 0xFB)]
    s['csw_flag_by_mode'] = {hex(k[0]) + ',csw=' + str(k[1]): v for k, v in
                             sorted(collections.Counter((r['mode'], r['csw']) for r in dec).items())}
    s['env_start_by_mode'] = {hex(k[0]) + ',' + str(k[1]): v for k, v in
                              sorted(collections.Counter((r['mode'], r['env_start']) for r in dec).items())}
    s['num_bits_non_csw'] = dict(collections.Counter(r['num_bits'] for r in nfa))
    n = len(dec)
    s['cmode1_share'] = share(sum(r['cmode'] == 1 for r in dec), n)
    s['core_switch'] = dict(
        csw_flag=sum(r['csw'] == 1 for r in dec), csw_flag_share=share(sum(r['csw'] == 1 for r in dec), n),
        prev_slot_family=dict(collections.Counter(r['prev_family'] for r in dec)),
        prev_slot_non_hq_share=share(sum(r['prev_family'] in ('ACELP', 'TCX') for r in dec), n),
        prev_slot_acelp_share=share(sum(r['prev_family'] == 'ACELP' for r in dec), n),
        csw_given_prev_acelp=share(sum(r['csw'] == 1 and r['prev_family'] == 'ACELP' for r in dec),
                                   sum(r['prev_family'] == 'ACELP' for r in dec)),
        prev_acelp_given_csw=share(sum(r['csw'] == 1 and r['prev_family'] == 'ACELP' for r in dec),
                                   sum(r['csw'] == 1 for r in dec)),
        dec_last_core_in=dict(collections.Counter(CORE.get(r['dec_last_core_in'], r['dec_last_core_in']) for r in dec)),
        dec_last_core_in_non_hq_share=share(sum(r['dec_last_core_in'] != HQ_CORE for r in dec), n),
        dec_last_core_in_acelp_not_csw=sum(r['dec_last_core_in'] == 0 and r['csw'] == 0 for r in dec),
        dec_last_core_in_hq_but_csw=sum(r['dec_last_core_in'] == HQ_CORE and r['csw'] == 1 for r in dec),
        note='csw = ACELP->HQ core_switching_flag read from the bitstream (mode octet bit 6, i.e. 0xFA/0xFB); '
             'prev_slot_* = clear mode octet of the previous broadcast slot; dec_last_core_in = decoder st->last_core '
             'before the frame (in stream A the previous slot is concealed, so it reflects the last good frame)')
    s['range_fail'] = sum(r['be_fail'] == 1 for r in dec)
    s['bitbudget_lt2_fail'] = sum(r['bb_fail'] == 1 for r in dec)
    s['bitalloc_lt0_fail'] = sum(r['ba_fail'] == 1 for r in dec)
    for key, sel in (('all', dec),) + tuple((CLASS[c], [r for r in dec if r['clas'] == c]) for c in (0, 1, 2)):
        d = dict(n=len(sel), cmode1_share=share(sum(r['cmode'] == 1 for r in sel), len(sel)),
                 env_end=dist(r['env_end'] for r in sel),
                 p2a_end=dist(r['p2a_end'] for r in sel),
                 flags_end=dist(r['flags_end'] for r in sel))
        if sel:
            d['env_end_gt128_by_cmode'] = dict(collections.Counter(
                f"cmode{r['cmode']}" for r in sel if r['env_end'] != '' and r['env_end'] > 128))
            d['flags_end_gt128_by_cmode'] = dict(collections.Counter(
                f"cmode{r['cmode']}" for r in sel if r['flags_end'] != '' and r['flags_end'] > 128))
            d['env_end_tail_gt116'] = dict(sorted(collections.Counter(
                r['env_end'] for r in sel if r['env_end'] != '' and r['env_end'] > 116).items()))
            d['flags_end_tail_gt120'] = dict(sorted(collections.Counter(
                r['flags_end'] for r in sel if r['flags_end'] != '' and r['flags_end'] > 120).items()))
            d['p2a_bits'] = dict(collections.Counter(r['p2a_end'] - r['env_end'] for r in sel if r['p2a_end'] != ''))
            d['ext_bits'] = dict(collections.Counter(r['ext_bits'] for r in sel if r['ext_bits'] != ''))
            d['tcq_start_tcq_end'] = dict(tcq_start=dist(r['tcq_start'] for r in sel),
                                          tcq_end=dict(collections.Counter(r['tcq_end'] for r in sel).most_common(8)))
        s[key] = d
    # band shortening (NORMAL only)
    nor = [r for r in dec if r['clas'] == 0 and r['n_short_read'] != '']
    sh = [r for r in nor if r['n_short'] >= 1]
    s['shortening'] = dict(
        normal=len(nor), read_ge1=sum(r['n_short_read'] >= 1 for r in nor), set_ge1=len(sh),
        set_ge1_share=share(len(sh), len(nor)),
        n_set_hist=dict(collections.Counter(r['n_short'] for r in nor)),
        n_read_hist=dict(collections.Counter(r['n_short_read'] for r in nor)),
        set_ge1_dec_prev_clas=dict(collections.Counter(CLASS.get(r['prev_hqswb_clas'], r['prev_hqswb_clas']) for r in sh)),
        set_ge1_with_set_flag_on_zero_peak=sum(any(r['short_mask'] >> j & 1 and r[f'pk{j}'] == 0 for j in range(4)) for r in sh),
        set_ge1_with_set_flag_on_nonzero_peak=sum(any(r['short_mask'] >> j & 1 and r[f'pk{j}'] != 0 for j in range(4)) for r in sh),
        set_ge1_prev_slot_family=dict(collections.Counter(r['prev_family'] for r in sh)))
    # right alignment
    ext = [r for r in dec if r['ext_end'] != '']
    s['ext_end'] = dict(n=len(ext), eq264=sum(r['ext_end'] == 264 for r in ext),
                        hist=dict(collections.Counter(r['ext_end'] for r in ext).most_common(10)),
                        by_clas={CLASS[c]: dict(collections.Counter(r['ext_end'] for r in ext if r['clas'] == c).most_common(6))
                                 for c in (0, 1, 2)},
                        fg_end_minus_tcq_end=dict(collections.Counter(r['fg_end'] - r['tcq_end'] for r in ext)),
                        tcq_used_minus_budget=dict(collections.Counter(
                            r['tcq_end'] - r['tcq_start'] - r['tcq_budget'] for r in ext).most_common(10)),
                        flags_to_tcq_gap=dict(collections.Counter(r['tcq_start'] - r['flags_end'] for r in ext)),
                        fg_end_hist=dict(collections.Counter(r['fg_end'] for r in ext).most_common(8)),
                        non_csw_eq264=sum(r['ext_end'] == 264 for r in ext if r['csw'] == 0),
                        non_csw=sum(r['csw'] == 0 for r in ext),
                        csw_ext_end=dict(collections.Counter(r['ext_end'] for r in ext if r['csw'] == 1)))
    if eligibility:
        def elig(r):
            return (r['_decoded_hq'] and r['csw'] == 0 and r['be_fail'] == 0 and r['flags_end'] != ''
                    and r['flags_end'] <= 128)
        el = [r for r in dec if elig(r)]
        s['eligible'] = dict(n=len(el), share_of_hq_mode=share(len(el), len(rs)), share_of_decoded=share(len(el), n),
                             by_clas=dict(collections.Counter(CLASS[r['clas']] for r in el)),
                             ineligible_reasons=dict(collections.Counter(
                                 'csw' if r['csw'] == 1 else 'range_fail' if r['be_fail'] == 1 else
                                 'no_flags_end' if r['flags_end'] == '' else 'flags_end>128'
                                 for r in dec if not elig(r))))
        s['eligible_alt_prev_slot_hq'] = share(sum(elig(r) and r['prev_family'] == 'HQ' for r in dec), n)
        s['eligible_note'] = ('memo rule: HQ mode octet, decoded as HQ, core_switching_flag 0, every band_energy in '
                              '[-6.7, 45], pointer after p2a and band-shortening flags <= 128; '
                              'eligible_alt_prev_slot_hq additionally requires the previous broadcast slot to be HQ '
                              '(excludes TCX->HQ and other->HQ transitions)')
        s['env_exact_le128'] = share(sum(r['env_end'] != '' and r['env_end'] <= 128 for r in dec), n)
        s['garbage_effects_after_bit128'] = dict(
            bitalloc_lt0=sum(r['ba_fail'] == 1 for r in dec), bitbudget_lt2=sum(r['bb_fail'] == 1 for r in dec),
            ext_end_hist=dict(collections.Counter(r['ext_end'] for r in dec).most_common(5)))
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', default=str(ROOT/'work/hq-stage0'))
    ap.add_argument('--check', action='store_true', help='also decode with the stock decoder and compare PCM')
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args()
    work = Path(a.work)
    sd = work/'streams'
    sd.mkdir(parents=True, exist_ok=True)
    tls, jobs = {}, []
    for cap in CAPTURES:
        tl = timelines(ROOT/'work/devsets'/f'{cap}.npz')
        tls[cap] = tl
        for name in ('A', 'B'):
            st = sd/f'{cap}_{name}.192'
            write_g192(st, tl['f' + name.lower()], tl['k' + name.lower()])
            jobs.append((cap, name, 'trace', TRACE_DEC, st, sd/f'{cap}_{name}.trace.raw', sd/f'{cap}_{name}.trace.err'))
            if a.check:
                jobs.append((cap, name, 'stock', STOCK_DEC, st, sd/f'{cap}_{name}.stock.raw', None))
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: (j, decode(j[3], j[4], j[5], j[6])), jobs))
    pcm = {(j[0], j[1], j[2]): h for j, h in res}
    checks = {}
    for cap in CAPTURES:
        for name in ('A', 'B'):
            st = sd/f'{cap}_{name}.192'
            checks[f'{cap}_{name}'] = dict(stream_sha256=hashlib.sha256(st.read_bytes()).hexdigest(),
                                           trace_pcm_sha256=pcm[(cap, name, 'trace')])
            if a.check:
                checks[f'{cap}_{name}']['stock_pcm_sha256'] = pcm[(cap, name, 'stock')]
                checks[f'{cap}_{name}']['identical'] = pcm[(cap, name, 'stock')] == pcm[(cap, name, 'trace')]
                (sd/f'{cap}_{name}.stock.raw').unlink()
            (sd/f'{cap}_{name}.trace.raw').unlink()
    rows = {}
    for cap in CAPTURES:
        tl = tls[cap]
        for name in ('A', 'B'):
            frm, ev = parse(sd/f'{cap}_{name}.trace.err', tl['n'])
            # every kept slot decoded as good, every erased slot as bad
            keep = tl['k' + name.lower()]
            bad_in = np.array([frm[i][0] for i in range(tl['n'])])
            assert ((bad_in == 0) == keep).all()
            rows[(cap, name)] = rows_for(cap, name, tl, keep, frm, ev)
    # consistency: role-0 pointer fields identical in A and B
    cons = {}
    for cap in CAPTURES:
        ra = {r['frame']: r for r in rows[(cap, 'A')] if r['role'] == 0}
        rb = {r['frame']: r for r in rows[(cap, 'B')] if r['role'] == 0}
        flds = ['clas', 'cmode', 'env_end', 'p2a_end', 'n_short', 'flags_end', 'tcq_start', 'tcq_end', 'fg_end', 'ext_end']
        diff = collections.Counter(f for k in ra for f in flds if ra[k][f] != rb[k][f])
        cons[cap] = dict(role0_frames=len(ra), fields_differing_A_vs_B=dict(diff))
    with gzip.open(work/'fieldmap-frames.csv.gz', 'wt', newline='') as fh:
        w = csv.DictWriter(fh, COLS + ['decoded_hq'], extrasaction='ignore')
        w.writeheader()
        for k in rows:
            for r in rows[k]:
                w.writerow(dict(r, decoded_hq=int(r['_decoded_hq'])))
    summ = dict(
        memo='HQ music consult memo (commit ee6495f), stage 0 item 2: field map on DEV words',
        decoder=str(TRACE_DEC.relative_to(ROOT)), stock_decoder=str(STOCK_DEC.relative_to(ROOT)),
        decode_command='EVS_dec -q 32 in.192 out.raw',
        bit_numbering='word bits from the start of the 33-octet word (payload bit p = word bit p+8); j4 = 104..111, j5 = 128..135',
        streams=dict(A='role 0 exact, all other slots erased', B='role 0 exact, role 1 good with j0..j4 unmasked and '
                     'j5..j10 ciphertext (word bits >= 128 garbage), roles 2-3 erased'),
        pcm_check=checks, role0_A_vs_B_consistency=cons, captures={})
    for cap in CAPTURES + ('pooled',):
        sel = (lambda nm: [r for c in CAPTURES for r in rows[(c, nm)]]) if cap == 'pooled' else (lambda nm: rows[(cap, nm)])
        tl = tls.get(cap)
        d = {}
        if tl:
            d['timeline'] = dict(first_counter=tl['first'], last_counter=tl['last'], slots=tl['n'], groups_in_file=tl['groups'],
                                 accepted_groups=tl['accepted'], good_slots_A=int(tl['ka'].sum()), good_slots_B=int(tl['kb'].sum()))
        d['role0_streamA'] = summarize(sel('A'), 0)
        d['role1_streamB'] = summarize(sel('B'), 1, eligibility=True)
        summ['captures'][cap] = d
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summ, indent=1, default=int) + '\n')
    print(json.dumps(dict(pcm_check=checks, consistency=cons), indent=1))
    P = summ['captures']['pooled']
    for k in ('role0_streamA', 'role1_streamB'):
        s = P[k]
        print(k, 'hq', s['hq_mode_words'], 'decoded', s['decoded_as_hq'], 'by_mode_clas', s['by_mode_clas'])
        for c in ('all', 'NORMAL', 'TRANSIENT', 'HARMONIC'):
            print('  ', c, 'n', s[c]['n'], 'env', {x: s[c]['env_end'].get(x) for x in ('share_le104', 'share_le112', 'share_le128', 'share_le136', 'max')},
                  'flags', {x: s[c]['flags_end'].get(x) for x in ('share_le104', 'share_le112', 'share_le128', 'share_le136', 'max')})
        print('   shortening', s['shortening'])
        print('   ext_end', s['ext_end']['n'], s['ext_end']['eq264'], s['ext_end']['hist'])
        if 'eligible' in s:
            print('   eligible', s['eligible'])


if __name__ == '__main__':
    main()
