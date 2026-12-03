#!/usr/bin/env python3
"""Recover the 16-byte text-tail key of one KCBS-2 group from that group alone.

Every group (counter c, phases 0-2) encrypts its three 16-byte text tails du[698:714] with the same
16 keystream bytes ks[0..15], which also mask role 0 (ks[0..10]) and role-1 bytes j = 0..4
(ks[11..15]). Three blocks under one key are a three-time pad. The plaintext is block-aligned
UTF-16LE Korean text records (two-byte header, text, CRC-16, zero padding) with 16-byte 0xBB fill
blocks between records, or the fixed March idle message. Each of the eight 16-bit code-unit
columns therefore sees three plaintext units under one 16-bit key, and adjacent columns are linked
by character bigrams.

The solver needs no carousel repetition, bulletin template or text from other recordings:

  1. a character model of general Korean (Wikipedia and public legal text, no KCBS text) gives a
     mixture likelihood for each plaintext unit: text character, record header (column 0 only),
     CRC, zero padding or fill;
  2. for each column, every one of the 65,536 keys is scored on its three units and the best
     `beam` survive;
  3. a Viterbi pass over the eight columns adds bigram evidence in each of the three blocks;
  4. the fixed idle message (phase 0 = 0xFF, phases 1-2 = framed 'TextMessage is sending...' with
     a valid CRC) is checked exactly and wins when it holds.

The output is a ranked key with a margin (log-likelihood gap to the best key that differs in some
column). A margin is evidence, not verification: a receiver must still apply its own acceptance
rule (for example the role-0 EVS check in group_key_audit.py) before treating audio as exact.

Usage as a library: build `TextModel.train(paths)` once, then `solve_group(tails, model)`.
"""
import binascii
import hashlib
import json
from pathlib import Path

import numpy as np

IDLE_MESSAGE = b'\x68\xf0TextMessage is sending...'
FILL = 0xBBBB
NUNITS = 8
HARD = -30.0
ACCEPT_MARGIN = 5.0   # frozen on DEV 2026-12-02 before any TEST run


def crc16(data):
    return binascii.crc_hqx(bytes(data), 0xffff) ^ 0xffff


def units_of(blocks):
    """(..., 16) uint8 -> (..., 8) int32 UTF-16LE code units."""
    b = np.asarray(blocks, dtype=np.int32)
    return b[..., 0::2] | (b[..., 1::2] << 8)


def key_bytes(unit_keys):
    """Eight 16-bit column keys -> 16 key bytes."""
    out = np.zeros(16, np.uint8)
    for u, k in enumerate(unit_keys):
        out[2*u] = k & 0xff
        out[2*u+1] = k >> 8
    return out


def idle_key(tails):
    """The key implied by the March idle message, or None when the three tails do not carry it."""
    tails = np.asarray(tails, np.uint8)
    k = tails[0] ^ 0xff
    msg = np.concatenate((tails[1] ^ k, tails[2] ^ k)).tobytes()
    n = len(IDLE_MESSAGE)
    if msg[:n] == IDLE_MESSAGE and crc16(msg[:n]) == int.from_bytes(msg[n:n+2], 'big'):
        return k
    return None


class TextModel:
    """Unit mixture and character bigram model over UTF-16 code units."""

    def __init__(self, lp_unit, lp_unit0, pmi, vocab_index, meta):
        self.lp_unit = lp_unit          # (65536,) log P(unit) for columns 1..7
        self.lp_unit0 = lp_unit0        # (65536,) log P(unit) for column 0 (headers allowed)
        self.pmi = pmi                  # (V, V) clipped bigram PMI, row = previous unit
        self.vocab_index = vocab_index  # (65536,) int32, 0 = out of vocabulary
        self.meta = meta

    # -- training ------------------------------------------------------------------------------
    @classmethod
    def train(cls, paths, *, vocab_size=6000, weights=None, pmi_clip=(-4.0, 6.0),
              w_fill=0.12, w_crc=0.02, w_pad=0.02, w_header=0.10):
        texts = []
        digests = []
        for p in paths:
            data = Path(p).read_bytes()
            digests.append(dict(path=str(p), sha256=hashlib.sha256(data).hexdigest()))
            texts.append(data.decode('utf-8', errors='ignore'))
        weights = weights or [1.0]*len(texts)
        uni = np.zeros(65536, np.float64)
        seqs = []
        for t, w in zip(texts, weights):
            # The broadcast text uses CR LF line ends; normalise the training text the same way.
            t = t.replace('\r\n', '\n').replace('\n', '\r\n')
            u = np.frombuffer(t.encode('utf-16-le', errors='ignore'), dtype='<u2').astype(np.int64)
            seqs.append((u, w))
            uni += w*np.bincount(u, minlength=65536)[:65536]
        base = np.full(65536, 1e-3/65536)
        base[0xAC00:0xD7A4] += 0.45/(0xD7A4-0xAC00)                 # Hangul syllables
        base[0x20:0x7f] += 0.35/(0x7f-0x20)                          # printable ASCII
        base[[0x0d, 0x0a]] += 0.02
        base[0x2000:0x2100] += 0.02/0x100                            # punctuation
        base[0x2100:0x2200] += 0.02/0x100                            # letterlike, e.g. U+2103
        base[0x3000:0x3040] += 0.03/0x40                             # CJK symbols and brackets
        base[0x3300:0x3400] += 0.03/0x100                            # CJK compatibility units
        base[0xff00:0xff60] += 0.02/0x60                             # full-width forms
        base[0x4e00:0xa000] += 0.02/(0xa000-0x4e00)                  # hanja
        base /= base.sum()
        n = uni.sum()
        alpha = 2000.0
        p_char = (uni + alpha*base)/(n + alpha)
        # Vocabulary for the bigram table: the most frequent units plus fill.
        order = np.argsort(-uni)
        vocab = [int(v) for v in order[:vocab_size-2] if uni[v] > 0]
        vocab = [FILL, 0] + [v for v in vocab if v not in (FILL, 0)]
        vocab_index = np.zeros(65536, np.int32)
        for i, v in enumerate(vocab, start=1):
            vocab_index[v] = i
        V = len(vocab) + 1
        big = np.zeros((V, V), np.float64)
        for u, w in seqs:
            a = vocab_index[u[:-1]]
            b = vocab_index[u[1:]]
            np.add.at(big, (a, b), w)
        row = big.sum(1, keepdims=True)
        p_uni_v = np.zeros(V)
        p_uni_v[1:] = p_char[np.array(vocab)]
        beta = 50.0
        cond = (big + beta*p_uni_v[None, :])/(row + beta)
        with np.errstate(divide='ignore', invalid='ignore'):
            pmi = np.log(cond) - np.log(p_uni_v[None, :])
        pmi[:, 0] = 0.0
        pmi[0, :] = 0.0
        pmi = np.nan_to_num(pmi, nan=0.0, posinf=0.0, neginf=pmi_clip[0])
        pmi = np.clip(pmi, *pmi_clip)
        # Fill occupies whole blocks and zero padding runs to the end of its block, so inside one
        # block a fill unit never touches a non-fill unit and padding is never followed by
        # anything else. Runs of fill or padding themselves carry no bigram evidence.
        f, z = vocab_index[FILL], vocab_index[0]
        pmi[f, :] = HARD
        pmi[:, f] = HARD
        pmi[f, f] = 0.0
        pmi[z, :] = HARD
        pmi[z, z] = 0.0
        pmi[:, z] = 0.0
        pmi = pmi.astype(np.float32)
        w_text = 1.0 - w_fill - w_crc - w_pad
        mix = w_text*p_char + w_crc/65536.0
        mix[FILL] += w_fill
        mix[0] += w_pad
        lp_unit = np.log(mix)
        # Column 0 can also hold a record header: b0 in {0x05, 0x85, 0x25, 0xa5}-like bytes with
        # the record length in its low three bits, b1 = (seq << 4) | (len & 0x0f).
        hdr = np.zeros(65536)
        for b0 in range(256):
            if b0 & 0x58:          # bits observed clear in every header of the record grammar
                continue
            for b1 in range(256):
                length = ((b0 & 7) << 4) | (b1 & 0x0f)
                if 2 <= length <= 92 and length % 2 == 0:
                    hdr[b0 | (b1 << 8)] = 1.0
        hdr /= hdr.sum()
        mix0 = (1.0 - w_header)*mix + w_header*hdr
        lp_unit0 = np.log(mix0)
        meta = dict(training=digests, vocab_size=V, alpha=alpha, beta=beta, pmi_clip=list(pmi_clip),
                    weights=dict(fill=w_fill, crc=w_crc, pad=w_pad, header=w_header))
        return cls(lp_unit.astype(np.float32), lp_unit0.astype(np.float32), pmi, vocab_index, meta)

    def cross_pmi(self):
        """Bigram table for text running across a block boundary: fill and padding are neutral."""
        if getattr(self, '_cross', None) is None:
            c = self.pmi.copy()
            for v in (FILL, 0):
                i = self.vocab_index[v]
                c[i, :] = 0.0
                c[:, i] = 0.0
            self._cross = c
        return self._cross

    def save(self, path):
        np.savez_compressed(path, lp_unit=self.lp_unit, lp_unit0=self.lp_unit0, pmi=self.pmi,
                            vocab_index=self.vocab_index, meta=json.dumps(self.meta))

    @classmethod
    def load(cls, path):
        with np.load(path) as z:
            return cls(z['lp_unit'], z['lp_unit0'], z['pmi'], z['vocab_index'], json.loads(str(z['meta'])))


def column_scores(model, cu, column):
    """Scores of all 65,536 keys for one column. cu: (P,) ciphertext units of that column."""
    keys = np.arange(65536, dtype=np.int32)
    lp = model.lp_unit0 if column == 0 else model.lp_unit
    s = np.zeros(65536, np.float32)
    for c in cu:
        s += lp[keys ^ int(c)]
    return s


def _transitions(model, cu, cand):
    """Within-block bigram matrices between adjacent columns, summed over the received blocks."""
    vi, pmi = model.vocab_index, model.pmi
    out = []
    for u in range(1, NUNITS):
        prev_units = cu[:, u-1][:, None] ^ cand[u-1][None, :]
        cur_units = cu[:, u][:, None] ^ cand[u][None, :]
        t = np.zeros((len(cand[u-1]), len(cand[u])), np.float64)
        for p in range(cu.shape[0]):
            t += pmi[vi[prev_units[p]]][:, vi[cur_units[p]]]
        out.append(t)
    return out


def _cross(model, cu, cand, phases):
    """Bigram matrix (column 7 key, column 0 key) for text running from one phase into the next."""
    vi, pmi = model.vocab_index, model.cross_pmi()
    t = np.zeros((len(cand[NUNITS-1]), len(cand[0])), np.float64)
    for i in range(len(phases)-1):
        if phases[i+1] != phases[i]+1:
            continue
        last = cu[i, NUNITS-1] ^ cand[NUNITS-1]
        first = cu[i+1, 0] ^ cand[0]
        t += pmi[vi[last]][:, vi[first]]
    return t


def solve_group(tails, model, *, beam=192, present=None, alternatives=4, cycle_beam=32,
                prev_unit=None, next_unit=None):
    """Best key for one group.

    tails: (3, 16) uint8 received tails; present: optional (3,) bool for phases actually received.
    The eight column keys form a cycle: within a block, column u-1 precedes column u, and the last
    column of phase p precedes the first column of phase p+1. The cycle is solved exactly for the
    `cycle_beam` best first-column keys.
    prev_unit / next_unit: optional plaintext units adjacent to this group in the text stream (the
    last unit of the previous group's phase 2, the first unit of the next group's phase 0), taken
    from already solved neighbours. They add bigram evidence to columns 0 and 7.
    Returns dict(ks, score, margin, provenance, column_margin, alternatives).
    """
    tails = np.asarray(tails, np.uint8)
    present = np.ones(len(tails), bool) if present is None else np.asarray(present, bool)
    if present.all():
        k = idle_key(tails)
        if k is not None:
            return dict(ks=k, score=float('inf'), margin=float('inf'), provenance='idle',
                        column_margin=[float('inf')]*NUNITS, alternatives=[])
    phases = np.flatnonzero(present)
    tails_units = units_of(tails)                                   # (3, 8), all phases
    cu = units_of(tails[present])                                   # (P, 8)
    cand, emis = [], []
    for u in range(NUNITS):
        s = column_scores(model, cu[:, u], u)
        cp = model.cross_pmi()
        vi = model.vocab_index
        keys = np.arange(65536, dtype=np.int32)
        if u == 0 and prev_unit is not None and present[0]:
            s = s + cp[vi[int(prev_unit)]][vi[keys ^ int(tails_units[0, 0])]]
        if u == NUNITS-1 and next_unit is not None and present[-1]:
            s = s + cp[vi[keys ^ int(tails_units[-1, NUNITS-1])], vi[int(next_unit)]]
        top = np.argpartition(-s, beam)[:beam]
        top = top[np.argsort(-s[top])]
        cand.append(top.astype(np.int32))
        emis.append(s[top].astype(np.float64))
    trans = _transitions(model, cu, cand)
    cross = _cross(model, cu, cand, phases)
    # Chain max-marginals of column 0 choose which first-column keys enter the exact cycle pass.
    bwd = np.zeros(beam)
    for u in range(NUNITS-1, 0, -1):
        bwd = np.max(trans[u-1] + (emis[u] + bwd)[None, :], axis=1)
    chain0 = emis[0] + bwd + np.max(cross, axis=0)
    starts = np.argsort(-chain0)[:cycle_beam]
    best = None
    maxmarg = [np.full(beam, -np.inf) for _ in range(NUNITS)]
    finals = []
    for i0 in starts:
        fwd = [np.full(beam, -np.inf)]
        fwd[0][i0] = emis[0][i0]
        args = []
        for u in range(1, NUNITS):
            tot = fwd[-1][:, None] + trans[u-1]
            a = np.argmax(tot, axis=0)
            args.append(a)
            fwd.append(tot[a, np.arange(beam)] + emis[u])
        bw = [None]*NUNITS
        bw[NUNITS-1] = cross[:, i0].copy()
        for u in range(NUNITS-2, -1, -1):
            bw[u] = np.max(trans[u] + (emis[u+1] + bw[u+1])[None, :], axis=1)
        for u in range(NUNITS):
            maxmarg[u] = np.maximum(maxmarg[u], fwd[u] + bw[u])
        last = fwd[-1] + cross[:, i0]
        end = int(np.argmax(last))
        total = float(last[end])
        idx = [end]
        for u in range(NUNITS-1, 0, -1):
            idx.append(int(args[u-1][idx[-1]]))
        idx.reverse()
        finals.append((total, [int(cand[u][i]) for u, i in enumerate(idx)]))
        if best is None or total > best[0]:
            best = finals[-1]
    best_score, best_keys = best
    column_margin = []
    for u in range(NUNITS):
        bi = int(np.flatnonzero(cand[u] == best_keys[u])[0])
        other = np.delete(maxmarg[u], bi)
        column_margin.append(float(maxmarg[u][bi] - other.max()))
    finals.sort(key=lambda x: -x[0])
    alts = []
    for s, k in finals:
        if k != best_keys and len(alts) < alternatives-1:
            alts.append(dict(score=s, ks=key_bytes(k).tobytes().hex()))
    return dict(ks=key_bytes(best_keys), score=best_score, margin=min(column_margin), provenance='text',
                column_margin=column_margin, alternatives=alts)


def solve_capture(counters, tails, model, *, present=None, passes=2, **kw):
    """Solve consecutive groups; later passes use neighbouring solutions as text context."""
    counters = np.asarray(counters, np.int64)
    n = len(counters)
    present = np.ones((n, 3), bool) if present is None else np.asarray(present, bool)
    pos = {int(c): i for i, c in enumerate(counters)}
    res = [solve_group(tails[i], model, present=present[i], **kw) for i in range(n)]
    for _ in range(passes-1):
        plain = [units_of(np.asarray(tails[i], np.uint8) ^ res[i]['ks']) for i in range(n)]
        new = []
        for i in range(n):
            p = pos.get(int(counters[i])-1)
            q = pos.get(int(counters[i])+1)
            prev_unit = int(plain[p][2, NUNITS-1]) if p is not None and present[p][2] else None
            next_unit = int(plain[q][0, 0]) if q is not None and present[q][0] else None
            new.append(solve_group(tails[i], model, present=present[i], prev_unit=prev_unit,
                                   next_unit=next_unit, **kw))
        res = new
    return res


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('train', help='train the character model from UTF-8 text files')
    t.add_argument('out')
    t.add_argument('texts', nargs='+')
    t.add_argument('--weights', help='comma-separated weight per text file (default 1 each)')
    s = sub.add_parser('solve', help='solve every complete group of a groups.npz (counters, du)')
    s.add_argument('model')
    s.add_argument('groups', help='npz with counters (N,) and du (N, 3, 716)')
    s.add_argument('out', help='output keys npz')
    s.add_argument('--min-margin', type=float, default=ACCEPT_MARGIN,
                   help='minimum Viterbi margin over columns 0-5 (key bytes 0-11) to accept')
    s.add_argument('--decoder', default=None, help='traced EVS decoder (group_key_audit.py --build)')
    s.add_argument('--no-evs', action='store_true', help='skip the role-0 EVS audit (never accept then)')
    a = ap.parse_args()
    if a.cmd == 'train':
        w = [float(x) for x in a.weights.split(',')] if a.weights else None
        m = TextModel.train(a.texts, weights=w)
        m.save(a.out)
        print(json.dumps(m.meta, indent=1))
        return
    model = TextModel.load(a.model)
    with np.load(a.groups) as z:
        counters = z['counters']
        du = z['du']
    summary = solve_and_audit(counters, du, model, a.out, min_margin=a.min_margin,
                              decoder=a.decoder, evs=not a.no_evs)
    print(json.dumps(summary, indent=1))


def solve_and_audit(counters, du, model, out, *, min_margin=None, decoder=None, evs=True, alternatives=6,
                    present=None, min_phases=3):
    """Solve all groups, audit the best and alternative keys on role 0, write keys npz.

    present: optional (N, 3) bool of received phases (default all). Groups with fewer than
    `min_phases` phases are solved but never accepted.
    """
    min_margin = ACCEPT_MARGIN if min_margin is None else min_margin
    tails = np.asarray(du)[:, :, 698:714]
    n = len(counters)
    present = np.ones((n, 3), bool) if present is None else np.asarray(present, bool)
    res = solve_capture(counters, tails, model, alternatives=alternatives, present=present)
    cands = []
    for i, r in enumerate(res):
        cands.append([r['ks']] + [np.frombuffer(bytes.fromhex(x['ks']), np.uint8) for x in r['alternatives']])
    flags = [[None]*len(c) for c in cands]
    if evs:
        from group_key_audit import role0_flags, TRACED
        items, own = [], []
        for i, c in enumerate(cands):
            for j, k in enumerate(c):
                items.append((du[i], k, present[i]))
                own.append((i, j))
        fl = role0_flags(items, decoder or TRACED)
        for (i, j), f in zip(own, fl):
            flags[i][j] = int(f)
    ks = np.zeros((n, 16), np.uint8)
    accepted = np.zeros(n, bool)
    choice = np.full(n, -1, np.int16)
    margin05 = np.array([min(r['column_margin'][:6]) for r in res], np.float32)
    margin = np.array([r['margin'] for r in res], np.float32)
    best_flags = np.array([-1 if flags[i][0] is None else flags[i][0] for i in range(n)], np.int16)
    prov = []
    for i in range(n):
        ks[i] = cands[i][0]
        prov.append(res[i]['provenance'])
        if not evs:
            continue
        for j, f in enumerate(flags[i]):
            if f == 0:
                ks[i] = cands[i][j]
                choice[i] = j
                break
        accepted[i] = (choice[i] >= 0 and present[i].sum() >= min_phases
                       and (margin05[i] >= min_margin or prov[i] == 'idle'))
    np.savez_compressed(out, counters=np.asarray(counters, np.uint32), ks=ks, accepted=accepted,
                        candidate_mask=np.repeat(accepted[:, None], 16, axis=1),
                        margin_bytes0_11=margin05, margin=margin, role0_flags_best=best_flags,
                        choice=choice, provenance=np.array(prov), present=present,
                        model_sha256=hashlib.sha256(model.pmi.tobytes()).hexdigest())
    return dict(groups=n, complete_groups=int(present.all(1).sum()), accepted=int(accepted.sum()),
                idle=prov.count('idle'), min_margin=min_margin, min_phases=min_phases, evs_audit=evs,
                note='accepted = role-0 EVS clean and margin over key bytes 0-11 at or above min_margin; '
                     'evidence, not verification')


if __name__ == '__main__':
    main()
