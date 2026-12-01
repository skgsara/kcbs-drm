#!/usr/bin/env python3
"""EXPLORATORY (not registered): how much does the reference decoder's LSF LVQ index-range check constrain the
14 role-level invisible bits (j0 b2-b7, j1) of roles 2-3?

Added after the design review (finding 3).  lsf_end_dec() ORs deindex_lvq()'s range flag into st->BER_detect
(lib_dec/lsf_dec.c:454-466; lib_com/mslvq_com.c:229-234).  No genuine encoder emits an out-of-range index, so
a hypothesis that makes any TCX20 frame of a role out of range is excluded exactly, frame-locally (the probe
cannot see it: LIGHT leaves at the end of dec_prm, before lsf_end_dec).

Method.
  1. Build scripts/lvq_range_harness.c in a temporary directory against the TCX20 probe's lib_com objects
     (reference code, unchanged) and read the allocation and the LVQ offset totals N1, N2 ('info').
  2. Closed form: deindex_lvq flags a range error iff index1 = floor(I / N2) >= N1, i.e. iff I >= N1*N2, with
     I = (idx1 << 15) + idx0 (divide_64_32 with the third short 0).  The closed form is checked against the
     harness ('check', the reference function itself) on random and boundary index pairs: it must agree on
     every one, or the script stops.
  3. Positive control: every genuine TCX20 frame of the ten spent sources must be in range (harness check).
  4. Per frame: share of the 255 wrong j1 mask values that put the frame out of range (j0 true), by SN / AR.
  5. Per role (roles 2 and 3, >= 4 TCX20 frames): all 16,383 wrong 14-bit hypotheses for (j0 b2-b7, j1),
     with j0 b0-b1 and every other byte true (field positions from the true marks); a hypothesis is excluded
     when any frame of the role is out of range.  Reported: excluded share, survivors, bits removed
     (log2(16384 / survivors)), j1-only hypotheses, and the I bits that take one value in every admissible
     hypothesis (the bits design.md section 6.4 commits by this exact rule).

Reads only the ten spent round-2 sources (r23lib.SPENT); one probe process.  Writes
results/exploratory_lsf_lvq_range.json.

Usage: PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 explore_lsf_lvq_range.py
"""
import json
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

import r23lib as L

REF = L.ROOT/'work/ref/evs/src/c-code'
OBJ = L.PROBE_DIR/'obj'
FLAGS = ['-O2', '-std=gnu99', '-fno-strict-aliasing', '-fwrapv', '-ffp-contract=off']


def build(tmp):
    objs = sorted(str(p) for p in OBJ.glob('lib_com_*.o'))
    exe = tmp/'lvq_range_harness'
    cmd = ['gcc', *FLAGS] + ['-I' + str(REF/s) for s in ('lib_com', 'lib_dec', 'lib_enc')] + \
        [str(L.HERE/'lvq_range_harness.c'), *objs, '-lm', '-o', str(exe)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('harness build failed:\n' + r.stderr[-3000:])
    return exe, len(objs)


def harness_check(exe, tmp, sf, i0, i1):
    t = np.stack([np.asarray(sf), np.asarray(i0), np.asarray(i1)], 1).astype('<i2')
    fi, fo = tmp/'in.bin', tmp/'out.bin'
    fi.write_bytes(t.tobytes())
    subprocess.run([str(exe), 'check', str(fi), str(fo)], check=True)
    out = np.frombuffer(fo.read_bytes(), np.uint8)
    if len(out) != len(t):
        raise SystemExit('harness returned %d flags for %d triples' % (len(out), len(t)))
    return out.astype(bool)


class Layout:
    """Split a 31-bit LSF field value (bit 30 = safety-net flag, bit 0 = last field bit) into the LVQ shorts."""

    def __init__(self, info):
        self.info = info
        self.lim = {1: info['N1_sn']*info['N2_sn'], 0: info['N1_ar']*info['N2_ar']}
        self.vq = {1: sum(info['bits0'][:-1]), 0: sum(info['bits1'][:-1])}       # MSVQ bits before the LVQ
        self.lvq = {1: info['lvq_bits_sn'], 0: info['lvq_bits_ar']}
        for s in (0, 1):
            assert 1 + self.vq[s] + self.lvq[s] == 31 and 15 < self.lvq[s] <= 30

    def shorts(self, field):
        field = np.asarray(field, np.int64)
        sn = (field >> 30) & 1
        out0, out1 = np.zeros_like(field), np.zeros_like(field)
        for s in (0, 1):
            rem = 30 - self.vq[s]                       # LVQ bits occupy field bits rem-1 .. 0
            n1 = self.lvq[s] - 15
            i0 = (field >> n1) & 0x7FFF                 # first-read 15 bits
            i1 = field & ((1 << n1) - 1)                # second-read bits
            assert rem == self.lvq[s]
            out0 = np.where(sn == s, i0, out0)
            out1 = np.where(sn == s, i1, out1)
        return sn, out0, out1

    def invalid(self, field):
        sn, i0, i1 = self.shorts(field)
        I = (i1 << 15) + i0
        return np.where(sn == 1, I >= self.lim[1], I >= self.lim[0])


def field_value(frame_bits, start):
    """31-bit LSF field starting at frame bit `start`, as an int (MSB first)."""
    v = 0
    for k in range(31):
        v = (v << 1) | int(frame_bits[start + k])
    return v


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261201)
    res = dict(label='EXPLORATORY: spent syn-dev sources only; LSF LVQ index-range check; not a registered '
                     'measurement', inputs={})
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        exe, nobj = build(tmp)
        info = json.loads(subprocess.run([str(exe), 'info'], capture_output=True, text=True, check=True).stdout)
        res['harness'] = dict(info=info, lib_com_objects=nobj, source='scripts/lvq_range_harness.c',
                              harness_sha256=L.sha256(L.HERE/'lvq_range_harness.c'))
        lay = Layout(info)
        res['valid_share_of_all_patterns'] = {
            'sn': lay.lim[1]/2.0**lay.lvq[1], 'ar': lay.lim[0]/2.0**lay.lvq[0]}
        # ---- 2. closed form vs the reference function
        tests = []
        for s in (1, 0):
            n1 = lay.lvq[s] - 15
            r0 = rng.integers(0, 1 << 15, 200000)
            r1 = rng.integers(0, 1 << n1, 200000)
            lim = lay.lim[s]
            edge = np.arange(max(lim - 3000, 0), min(lim + 3000, 1 << lay.lvq[s]))
            top1 = np.repeat(np.arange(1 << n1), 4)
            top0 = np.tile(np.array([0, 1, 0x7FFE, 0x7FFF]), 1 << n1)
            i0 = np.concatenate([r0, edge & 0x7FFF, top0])
            i1 = np.concatenate([r1, edge >> 15, top1])
            tests.append((np.full(len(i0), s), i0, i1))
        sf = np.concatenate([t[0] for t in tests])
        i0 = np.concatenate([t[1] for t in tests])
        i1 = np.concatenate([t[2] for t in tests])
        ref = harness_check(exe, tmp, sf, i0, i1)
        lim = np.where(sf == 1, lay.lim[1], lay.lim[0])
        closed = ((i1.astype(np.int64) << 15) + i0) >= lim
        res['closed_form_check'] = dict(pairs=int(len(sf)), disagreements=int((ref != closed).sum()),
                                        harness_flagged=int(ref.sum()))
        if (ref != closed).any():
            L.jdump(res, 'exploratory_lsf_lvq_range.json')
            raise SystemExit('closed form disagrees with deindex_lvq; stopping')
        # ---- 3-5. spent sources
        per_frame = dict(sn=[], ar=[])
        n_frames, n_genuine_bad, field_len_bad = 0, 0, 0
        roles = {2: [], 3: []}
        hyp = np.arange(1 << 14)
        with L.TcxProbe() as tp:
            for name in L.SPENT:
                fr, inp = L.load_flat(name)
                res['inputs'].update(inp)
                tcx = L.core_class(fr[:, 0]) == 1
                idx = np.where(tcx)[0]
                R = tp.light(fr[idx], compact=1)
                m = R['marks'].astype(int)
                st, en = m[:, L.MI['before_lpc']], m[:, L.MI['after_lpc']]
                good = (en - st) == 31
                field_len_bad += int((~good).sum())
                bits = np.unpackbits(fr[idx], axis=1)
                fields = np.array([field_value(bits[k], st[k]) if good[k] else 0 for k in range(len(idx))], np.int64)
                sn, a0, a1 = lay.shorts(fields)
                flag = harness_check(exe, tmp, sn[good], a0[good], a1[good])
                n_frames += int(good.sum())
                n_genuine_bad += int(flag.sum())
                # ---- 4. per frame, wrong j1 (frame bits 32..39), j0 true
                pos = {int(f): k for k, f in enumerate(idx)}
                j1_delta = np.zeros((len(idx), 256), np.int64)
                for bt in range(8):
                    p = 32 + bt
                    inside = good & (p >= st) & (p < en)
                    d = np.where(inside, np.int64(1) << np.clip(30 - (p - st), 0, 30), 0)
                    j1_delta ^= ((np.arange(256) >> (7 - bt)) & 1)[None, :] * d[:, None]
                inv1 = lay.invalid(fields[:, None] ^ j1_delta)                 # (frames, 256); column 0 = truth
                for k in np.where(good)[0]:
                    per_frame['sn' if sn[k] else 'ar'].append(float(inv1[k, 1:].mean()))
                # ---- 5. per role, 14-bit hypotheses (j0 b2..b7 = frame bits 10..15, j1 = 32..39)
                mbits = list(range(10, 16)) + list(range(32, 40))         # hypothesis bit k -> frame bit mbits[k]
                for g in range(len(fr)//60):
                    for r in (2, 3):
                        ks = [pos[f] for f in range(60*g + r, 60*g + 60, 4) if f in pos and good[pos[f]]]
                        if len(ks) < 4:
                            continue
                        excl = np.zeros(1 << 14, bool)
                        excl_j1 = np.zeros(256, bool)
                        for k in ks:
                            d_all = np.zeros(1 << 14, np.int64)
                            for b, p in enumerate(mbits):
                                if st[k] <= p < en[k]:
                                    d_all ^= ((hyp >> (13 - b)) & 1) * (np.int64(1) << (30 - (p - st[k])))
                            excl |= lay.invalid(fields[k] ^ d_all)
                            excl_j1 |= inv1[k]
                        nsurv = int((~excl).sum())
                        b2ok = excl[:1 << 13]                   # hypotheses with j0 b2 (frame bit 10) true
                        nsurv13 = int((~b2ok).sum())
                        adm = hyp[~excl]                        # admissible hypotheses (truth = 0 always among them)
                        pinned = [b for b in range(14) if not ((adm >> (13 - b)) & 1).any()]
                        roles[r].append(dict(src=name, g=g, n_tcx=len(ks), n_sn=int(sum(sn[k] for k in ks)),
                                             excluded_14=int(excl[1:].sum()), survivors_14=nsurv,
                                             bits_removed_14=float(np.log2((1 << 14)/max(nsurv, 1))),
                                             truth_excluded=bool(excl[0]), excluded_j1=int(excl_j1[1:].sum()),
                                             sn_flag_pinned=bool(excl[1 << 13:].all()),
                                             pinned_bits=pinned,     # 0..5 = j0 b2..b7, 6..13 = j1 b0..b7
                                             bits_removed_13_given_b2=float(np.log2((1 << 13)/max(nsurv13, 1)))))
                print('%-24s frames %6d  %.0fs' % (name, n_frames, time.time() - t0), flush=True)
    res['positive_control'] = dict(genuine_tcx20_frames=n_frames, out_of_range=n_genuine_bad,
                                   frames_without_31_bit_field=field_len_bad)
    pf = {k: np.array(v) for k, v in per_frame.items()}
    res['per_frame_wrong_j1'] = {k: dict(frames=int(len(v)), mean_share_invalid=float(v.mean()) if len(v) else None,
                                         share_frames_with_any_invalid=float((v > 0).mean()) if len(v) else None,
                                         median_share_invalid=float(np.median(v)) if len(v) else None)
                                 for k, v in pf.items()}
    summ = {}
    for r, rows in roles.items():
        e14 = np.array([x['excluded_14'] for x in rows])
        b14 = np.array([x['bits_removed_14'] for x in rows])
        ej1 = np.array([x['excluded_j1'] for x in rows])
        summ['role%d' % r] = dict(
            roles=len(rows), truth_excluded=int(sum(x['truth_excluded'] for x in rows)),
            excluded_share_14bit=dict(mean=float(e14.mean()/16383), median=float(np.median(e14)/16383),
                                      roles_with_any=int((e14 > 0).sum())),
            bits_removed_14bit=dict(mean=float(b14.mean()), median=float(np.median(b14)),
                                    p90=float(np.quantile(b14, 0.9)), max=float(b14.max())),
            excluded_share_j1_only=dict(mean=float(ej1.mean()/255), median=float(np.median(ej1)/255),
                                        roles_with_any=int((ej1 > 0).sum())),
            j0_b2_pinned_roles=int(sum(x['sn_flag_pinned'] for x in rows)),
            # I bits with one value in every admissible hypothesis: committed by the exact rule of design.md 6.4
            pinned_i_bits_per_role=dict(mean=float(np.mean([len(x['pinned_bits']) for x in rows])),
                                        roles_with_any=int(sum(1 for x in rows if x['pinned_bits']))),
            pinned_roles_by_bit={('j0.b%d' % (b + 2) if b < 6 else 'j1.b%d' % (b - 6)):
                                 int(sum(1 for x in rows if b in x['pinned_bits'])) for b in range(14)},
            bits_removed_13bit_given_j0_b2=dict(
                mean=float(np.mean([x['bits_removed_13_given_b2'] for x in rows])),
                median=float(np.median([x['bits_removed_13_given_b2'] for x in rows])),
                p90=float(np.quantile([x['bits_removed_13_given_b2'] for x in rows], 0.9))))
    res['per_role'] = summ
    res['roles'] = roles
    res['seconds'] = time.time() - t0
    p = L.jdump(res, 'exploratory_lsf_lvq_range.json')
    print('wrote', p, '%.0fs' % res['seconds'])
    print(json.dumps({k: res[k] for k in ('harness', 'valid_share_of_all_patterns', 'closed_form_check',
                                          'positive_control', 'per_frame_wrong_j1', 'per_role')}, indent=1))


if __name__ == '__main__':
    main()
